"""CSV and Markdown export for flock logs."""

from __future__ import annotations

import csv
import io

from .analysis import compute_stats, price_per_kg_at
from .store import format_age


def _one_line(value: str) -> str:
    return " ".join(str(value).split())


def _cell(value: str) -> str:
    return _one_line(value).replace("|", "\\|")


def to_csv(data: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "date",
            "eggs",
            "feed_kg",
            "feed_price_per_kg",
            "feed_cost",
            "molt",
            "predator",
            "notes",
            "treatments",
        ]
    )
    purchases = data.get("feed_purchases", [])
    for entry in sorted(data.get("entries", []), key=lambda e: e["date"]):
        price = price_per_kg_at(purchases, entry["date"])
        feed_kg = entry.get("feed_kg", 0.0)
        writer.writerow(
            [
                entry["date"],
                entry.get("eggs", 0),
                f"{feed_kg:g}",
                f"{price:.4f}" if price is not None else "",
                f"{feed_kg * price:.2f}" if price is not None else "",
                "yes" if entry.get("molt") else "no",
                "yes" if entry.get("predator") else "no",
                _one_line(entry.get("notes", "")),
                "; ".join(entry.get("treatments", [])),
            ]
        )
    return buffer.getvalue()


def to_markdown(data: dict, window: int = 30) -> str:
    stats = compute_stats(data, window=window)
    lines: list[str] = []
    lines.append("# Backyard Chicken Flock Log")
    lines.append("")
    lines.append(
        f"Summary for the {stats['window_days']} days ending {stats['as_of']} "
        f"({stats['days_recorded']} recorded day(s))."
    )
    lines.append("")
    lines.append("## Production and feed cost")
    lines.append("")
    lines.append(f"- Eggs collected: {stats['total_eggs']}")
    if stats["eggs_per_recorded_day"] is not None:
        lines.append(f"- Eggs per recorded day: {stats['eggs_per_recorded_day']}")
    lines.append(f"- Feed used: {stats['total_feed_kg']} kg")
    lines.append(f"- Active hens: {stats['active_hens']}")
    if stats["feed_cost_per_kg"] is not None:
        lines.append(f"- Feed price: ${stats['feed_cost_per_kg']:.2f} per kg")
    if stats["total_feed_cost"] is not None:
        lines.append(f"- Feed spend on recorded use: ${stats['total_feed_cost']:.2f}")
    if stats["feed_cost_per_egg"] is not None:
        lines.append(f"- **Feed cost per egg: ${stats['feed_cost_per_egg']:.2f}**")
    else:
        lines.append(
            "- Feed cost per egg: not available (add a feed purchase and daily feed use)."
        )
    lines.append(f"- Molt days: {stats['molt_days']}")
    lines.append(f"- Predator event days: {stats['predator_days']}")
    lines.append("")
    decline = stats["decline"]
    heading = "## Declining production" if decline["declining"] else "## Production trend"
    lines.append(heading)
    lines.append("")
    lines.append(decline["reason"])
    lines.append("")

    if stats["hens"]:
        lines.append("## Hens")
        lines.append("")
        lines.append("| Name | Hatch date | Age | Status |")
        lines.append("| --- | --- | --- | --- |")
        for hen in stats["hens"]:
            lines.append(
                f"| {_cell(hen['name'])} | {hen['hatch_date']} | "
                f"{format_age(hen['age_days'])} | {_cell(hen['status'])} |"
            )
        lines.append("")

    if stats["treatment_notes"]:
        lines.append("## Care and treatment notes")
        lines.append("")
        for item in stats["treatment_notes"]:
            lines.append(f"- {item['date']}: {'; '.join(_one_line(t) for t in item['treatments'])}")
        lines.append("")

    lines.append("## Daily entries")
    lines.append("")
    lines.append("| Date | Eggs | Feed kg | Molt | Predator | Notes | Treatments |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for entry in sorted(data.get("entries", []), key=lambda e: e["date"]):
        lines.append(
            "| {date} | {eggs} | {feed} | {molt} | {predator} | {notes} | {treatments} |".format(
                date=entry["date"],
                eggs=entry.get("eggs", 0),
                feed=f"{entry.get('feed_kg', 0.0):g}",
                molt="yes" if entry.get("molt") else "no",
                predator="yes" if entry.get("predator") else "no",
                notes=_cell(entry.get("notes", "")),
                treatments=_cell("; ".join(entry.get("treatments", []))),
            )
        )
    lines.append("")
    lines.append(
        "_Educational record keeping only. Not veterinary advice. "
        "Consult a veterinarian for flock health concerns._"
    )
    lines.append("")
    return "\n".join(lines)
