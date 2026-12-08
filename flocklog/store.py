"""Local JSON storage for the flock log."""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

SCHEMA_VERSION = 1
DEFAULT_FILENAME = "flock.json"


class StoreError(Exception):
    """Raised when the log cannot be read, written, or validated."""


def resolve_path(path: str | os.PathLike[str] | None = None) -> Path:
    if path:
        return Path(path)
    env_path = os.environ.get("FLOCKLOG_FILE")
    if env_path:
        return Path(env_path)
    return Path(DEFAULT_FILENAME)


def empty_log() -> dict:
    return {
        "version": SCHEMA_VERSION,
        "hens": [],
        "entries": [],
        "feed_purchases": [],
    }


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise StoreError(f"Invalid date {value!r}. Use YYYY-MM-DD.")


def load(path: str | os.PathLike[str] | None = None) -> tuple[dict, Path]:
    resolved = resolve_path(path)
    if not resolved.exists():
        raise StoreError(
            f"No flock log found at {resolved}. Run 'flocklog init' first."
        )
    try:
        data = json.loads(resolved.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StoreError(f"Could not parse {resolved}: {exc}")
    if not isinstance(data, dict):
        raise StoreError(f"Log file {resolved} does not contain a JSON object.")
    data.setdefault("version", SCHEMA_VERSION)
    data.setdefault("hens", [])
    data.setdefault("entries", [])
    data.setdefault("feed_purchases", [])
    return data, resolved


def save(data: dict, path: str | os.PathLike[str] | None = None) -> Path:
    resolved = resolve_path(path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    tmp = resolved.with_suffix(resolved.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(resolved)
    return resolved


def add_hen(data: dict, name: str, hatch_date: str, status: str = "active") -> dict:
    name = name.strip()
    if not name:
        raise StoreError("Hen name cannot be empty.")
    if any(h["name"].strip().lower() == name.lower() for h in data["hens"]):
        raise StoreError(f"A hen named {name!r} already exists.")
    hatched = parse_date(hatch_date)
    if hatched > date.today():
        raise StoreError("Hatch date cannot be in the future.")
    hen = {"name": name, "hatch_date": hatched.isoformat(), "status": status}
    data["hens"].append(hen)
    data["hens"].sort(key=lambda h: h["name"].lower())
    return hen


def upsert_entry(
    data: dict,
    on_date: str,
    eggs: int | None = None,
    feed_kg: float | None = None,
    molt: bool = False,
    predator: bool = False,
    note: str | None = None,
    treatments: list[str] | None = None,
) -> dict:
    day = parse_date(on_date).isoformat()
    if eggs is not None and eggs < 0:
        raise StoreError("Egg count cannot be negative.")
    if feed_kg is not None and feed_kg < 0:
        raise StoreError("Feed amount cannot be negative.")
    if eggs is None and feed_kg is None and not molt and not predator and not note and not treatments:
        raise StoreError("Log at least one of eggs, feed, molt, predator, note, or treatment.")

    existing = next((e for e in data["entries"] if e["date"] == day), None)
    if existing is None:
        existing = {
            "date": day,
            "eggs": 0,
            "feed_kg": 0.0,
            "molt": False,
            "predator": False,
            "notes": "",
            "treatments": [],
        }
        data["entries"].append(existing)

    if eggs is not None:
        existing["eggs"] = int(eggs)
    if feed_kg is not None:
        existing["feed_kg"] = float(feed_kg)
    if molt:
        existing["molt"] = True
    if predator:
        existing["predator"] = True
    if note:
        existing["notes"] = (existing["notes"] + " " + note.strip()).strip()
    if treatments:
        existing["treatments"].extend(t.strip() for t in treatments if t.strip())

    data["entries"].sort(key=lambda e: e["date"])
    return existing


def add_feed_purchase(data: dict, on_date: str, kg: float, cost: float) -> dict:
    if kg <= 0:
        raise StoreError("Feed purchase weight must be greater than zero.")
    if cost < 0:
        raise StoreError("Feed purchase cost cannot be negative.")
    purchase = {
        "date": parse_date(on_date).isoformat(),
        "kg": float(kg),
        "cost": float(cost),
    }
    data["feed_purchases"].append(purchase)
    data["feed_purchases"].sort(key=lambda p: p["date"])
    return purchase


def hen_age_days(hatch_date: str, as_of: date | None = None) -> int:
    as_of = as_of or date.today()
    return max(0, (as_of - parse_date(hatch_date)).days)


def format_age(days: int) -> str:
    if days < 7:
        return f"{days}d"
    if days < 365:
        weeks = days // 7
        remainder = days % 7
        return f"{weeks}w {remainder}d"
    years = days // 365
    months = (days % 365) // 30
    return f"{years}y {months}m"


def active_hens(data: dict) -> list[dict]:
    return [h for h in data["hens"] if h.get("status", "active") == "active"]


def parse_window(window: int) -> int:
    if window < 1:
        raise StoreError("Window must be at least 1 day.")
    return window


def window_bounds(as_of: date, days: int) -> tuple[date, date]:
    return as_of - timedelta(days=days - 1), as_of
