"""Aggregate a flock log into production, cost, and decline signals."""

from __future__ import annotations

from datetime import date, timedelta

from .store import hen_age_days, parse_date

DEFAULT_WINDOW = 30
RECENT_DAYS = 7
BASELINE_DAYS = 21
MIN_RECORDED_DAYS = 4
DECLINE_RATIO = 0.20
MIN_ABS_DROP = 0.5


def _entries_between(entries: list[dict], start: date, end: date) -> list[dict]:
    return [e for e in entries if start <= parse_date(e["date"]) <= end]


def price_per_kg_at(purchases: list[dict], on_date: str) -> float | None:
    """Return the feed price per kg from the latest purchase on or before a date."""
    target = parse_date(on_date)
    price = None
    for purchase in purchases:
        if parse_date(purchase["date"]) <= target and purchase["kg"] > 0:
            price = purchase["cost"] / purchase["kg"]
    return price


def latest_entry_date(entries: list[dict]) -> date | None:
    if not entries:
        return None
    return max(parse_date(e["date"]) for e in entries)


def detect_decline(
    entries: list[dict],
    as_of: date | None = None,
    recent_days: int = RECENT_DAYS,
    baseline_days: int = BASELINE_DAYS,
    min_recorded_days: int = MIN_RECORDED_DAYS,
    threshold: float = DECLINE_RATIO,
    min_abs_drop: float = MIN_ABS_DROP,
) -> dict:
    as_of = as_of or latest_entry_date(entries)
    if as_of is None:
        return {
            "declining": False,
            "reason": "No daily entries recorded yet.",
            "recent_average": None,
            "baseline_average": None,
            "drop_ratio": None,
            "recent_days": 0,
            "baseline_days": 0,
            "molt_days_recent": 0,
            "predator_days_recent": 0,
        }

    recent_start = as_of - timedelta(days=recent_days - 1)
    baseline_end = recent_start - timedelta(days=1)
    baseline_start = baseline_end - timedelta(days=baseline_days - 1)

    recent = _entries_between(entries, recent_start, as_of)
    baseline = _entries_between(entries, baseline_start, baseline_end)

    result = {
        "declining": False,
        "reason": "",
        "recent_average": None,
        "baseline_average": None,
        "drop_ratio": None,
        "recent_days": len(recent),
        "baseline_days": len(baseline),
        "molt_days_recent": sum(1 for e in recent if e.get("molt")),
        "predator_days_recent": sum(1 for e in recent if e.get("predator")),
    }

    if len(recent) < min_recorded_days or len(baseline) < min_recorded_days:
        result["reason"] = (
            "Not enough recorded days to judge a trend "
            f"({len(recent)} recent, {len(baseline)} baseline; "
            f"need {min_recorded_days} each)."
        )
        return result

    recent_avg = sum(e.get("eggs", 0) for e in recent) / len(recent)
    baseline_avg = sum(e.get("eggs", 0) for e in baseline) / len(baseline)
    result["recent_average"] = round(recent_avg, 2)
    result["baseline_average"] = round(baseline_avg, 2)

    if baseline_avg <= 0:
        result["reason"] = "Baseline window has no egg production, so no decline is computed."
        return result

    drop = baseline_avg - recent_avg
    ratio = drop / baseline_avg
    result["drop_ratio"] = round(ratio, 3)

    if ratio >= threshold and drop >= min_abs_drop:
        result["declining"] = True
        details = [
            f"Eggs per recorded day fell from {baseline_avg:.2f} to {recent_avg:.2f} "
            f"({ratio * 100:.0f}% drop)."
        ]
        if result["molt_days_recent"]:
            details.append(f"{result['molt_days_recent']} molt day(s) in the recent window may explain it.")
        if result["predator_days_recent"]:
            details.append(f"{result['predator_days_recent']} predator event(s) in the recent window.")
        details.append("Check hen age, molt status, feed, water, light, and predator signs.")
        result["reason"] = " ".join(details)
    else:
        result["reason"] = (
            f"No meaningful decline: recent {recent_avg:.2f} vs baseline "
            f"{baseline_avg:.2f} eggs per recorded day."
        )
    return result


def compute_stats(
    data: dict,
    window: int = DEFAULT_WINDOW,
    as_of: date | None = None,
) -> dict:
    entries = data.get("entries", [])
    purchases = data.get("feed_purchases", [])
    hens = data.get("hens", [])

    as_of = as_of or latest_entry_date(entries) or date.today()
    start = as_of - timedelta(days=window - 1)
    window_entries = _entries_between(entries, start, as_of)

    total_eggs = sum(e.get("eggs", 0) for e in window_entries)
    total_feed_kg = sum(e.get("feed_kg", 0.0) for e in window_entries)

    priced_feed_kg = 0.0
    priced_feed_cost = 0.0
    for entry in window_entries:
        price = price_per_kg_at(purchases, entry["date"])
        if price is not None:
            priced_feed_kg += entry.get("feed_kg", 0.0)
            priced_feed_cost += entry.get("feed_kg", 0.0) * price

    feed_cost_per_egg = (
        priced_feed_cost / total_eggs if total_eggs > 0 and priced_feed_kg > 0 else None
    )
    feed_cost_per_kg = (
        priced_feed_cost / priced_feed_kg if priced_feed_kg > 0 else None
    )
    coverage = priced_feed_kg / total_feed_kg if total_feed_kg > 0 else None

    hen_rows = []
    for hen in hens:
        age = hen_age_days(hen["hatch_date"], as_of=as_of)
        hen_rows.append(
            {
                "name": hen["name"],
                "hatch_date": hen["hatch_date"],
                "status": hen.get("status", "active"),
                "age_days": age,
            }
        )

    molt_days = sum(1 for e in window_entries if e.get("molt"))
    predator_days = sum(1 for e in window_entries if e.get("predator"))
    treatment_notes = [
        {"date": e["date"], "treatments": list(e.get("treatments", []))}
        for e in window_entries
        if e.get("treatments")
    ]

    return {
        "as_of": as_of.isoformat(),
        "window_start": start.isoformat(),
        "window_days": window,
        "days_recorded": len(window_entries),
        "total_eggs": total_eggs,
        "eggs_per_recorded_day": round(total_eggs / len(window_entries), 2)
        if window_entries
        else None,
        "total_feed_kg": round(total_feed_kg, 3),
        "feed_cost_per_kg": round(feed_cost_per_kg, 4) if feed_cost_per_kg is not None else None,
        "total_feed_cost": round(priced_feed_cost, 2) if priced_feed_kg > 0 else None,
        "feed_cost_per_egg": round(feed_cost_per_egg, 4)
        if feed_cost_per_egg is not None
        else None,
        "feed_cost_coverage": round(coverage, 3) if coverage is not None else None,
        "molt_days": molt_days,
        "predator_days": predator_days,
        "treatment_notes": treatment_notes,
        "hens": hen_rows,
        "active_hens": sum(1 for h in hens if h.get("status", "active") == "active"),
        "decline": detect_decline(entries, as_of=as_of),
    }
