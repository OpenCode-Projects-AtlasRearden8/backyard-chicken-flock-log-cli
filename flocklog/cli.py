"""Command-line interface for the flock log."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .analysis import compute_stats
from .export import to_csv, to_markdown
from .store import (
    StoreError,
    add_feed_purchase,
    add_hen,
    empty_log,
    format_age,
    hen_age_days,
    load,
    parse_window,
    save,
    upsert_entry,
)
from .summarizer import SummarizerError, summarize


def _format_stats(data: dict, window: int) -> str:
    stats = compute_stats(data, window=window)
    lines = [
        f"Flock summary: {stats['window_start']} to {stats['as_of']} "
        f"({stats['days_recorded']} recorded day(s) in a {stats['window_days']}-day window)",
        "",
        f"Eggs collected : {stats['total_eggs']}",
    ]
    if stats["eggs_per_recorded_day"] is not None:
        lines.append(f"Eggs per day   : {stats['eggs_per_recorded_day']} (recorded days only)")
    lines.append(f"Feed used      : {stats['total_feed_kg']} kg")
    lines.append(f"Active hens    : {stats['active_hens']}")
    if stats["feed_cost_per_kg"] is not None:
        lines.append(f"Feed price     : ${stats['feed_cost_per_kg']:.2f}/kg")
    if stats["total_feed_cost"] is not None:
        lines.append(f"Feed spend     : ${stats['total_feed_cost']:.2f}")
    if stats["feed_cost_per_egg"] is not None:
        lines.append(f"Feed cost/egg  : ${stats['feed_cost_per_egg']:.2f}")
        if stats["feed_cost_coverage"] is not None and stats["feed_cost_coverage"] < 1:
            lines.append(
                f"  (price known for {stats['feed_cost_coverage'] * 100:.0f}% of feed used)"
            )
    else:
        lines.append("Feed cost/egg  : unavailable (add a feed purchase and daily feed use)")
    lines.append(f"Molt days      : {stats['molt_days']}")
    lines.append(f"Predator days  : {stats['predator_days']}")
    lines.append("")

    decline = stats["decline"]
    label = "DECLINING" if decline["declining"] else "trend"
    lines.append(f"Production {label}: {decline['reason']}")
    lines.append("")

    if stats["hens"]:
        lines.append("Hens:")
        for hen in stats["hens"]:
            lines.append(
                f"  - {hen['name']}: {format_age(hen['age_days'])} old, {hen['status']}"
            )
        lines.append("")

    if stats["treatment_notes"]:
        lines.append("Care notes:")
        for item in stats["treatment_notes"]:
            lines.append(f"  - {item['date']}: {'; '.join(item['treatments'])}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def cmd_init(args: argparse.Namespace) -> int:
    from .store import resolve_path

    path = resolve_path(args.file)
    if path.exists() and not args.force:
        raise StoreError(f"{path} already exists. Use --force to overwrite.")
    save(empty_log(), path)
    print(f"Created flock log at {path}")
    return 0


def cmd_hen_add(args: argparse.Namespace) -> int:
    data, path = load(args.file)
    hen = add_hen(data, args.name, args.hatch, args.status)
    save(data, path)
    print(f"Added hen {hen['name']} (hatched {hen['hatch_date']}, {hen['status']}).")
    return 0


def cmd_hen_list(args: argparse.Namespace) -> int:
    data, _ = load(args.file)
    if not data["hens"]:
        print("No hens recorded yet. Add one with: flocklog hen add NAME --hatch YYYY-MM-DD")
        return 0
    print(f"{'Name':<20} {'Hatched':<12} {'Age':<10} Status")
    print("-" * 55)
    for hen in data["hens"]:
        age = format_age(hen_age_days(hen["hatch_date"]))
        print(f"{hen['name']:<20} {hen['hatch_date']:<12} {age:<10} {hen.get('status', 'active')}")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    data, path = load(args.file)
    entry = upsert_entry(
        data,
        args.date,
        eggs=args.eggs,
        feed_kg=args.feed_kg,
        molt=args.molt,
        predator=args.predator,
        note=args.note,
        treatments=args.treatment,
    )
    save(data, path)
    print(
        f"Saved {entry['date']}: {entry['eggs']} egg(s), {entry['feed_kg']:g} kg feed"
        + (", molt" if entry["molt"] else "")
        + (", predator event" if entry["predator"] else "")
        + "."
    )
    return 0


def cmd_feed_add(args: argparse.Namespace) -> int:
    data, path = load(args.file)
    purchase = add_feed_purchase(data, args.date, args.kg, args.cost)
    save(data, path)
    per_kg = purchase["cost"] / purchase["kg"]
    print(
        f"Recorded {purchase['kg']:g} kg feed for ${purchase['cost']:.2f} "
        f"(${per_kg:.2f}/kg) on {purchase['date']}."
    )
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    data, _ = load(args.file)
    window = parse_window(args.window)
    sys.stdout.write(_format_stats(data, window))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    data, _ = load(args.file)
    window = parse_window(args.window)
    if args.format == "csv":
        text = to_csv(data)
    else:
        text = to_markdown(data, window=window)
    if args.out:
        from pathlib import Path

        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"Wrote {args.format} export to {out}")
    else:
        sys.stdout.write(text)
    return 0


def cmd_summarize(args: argparse.Namespace) -> int:
    data, _ = load(args.file)
    window = parse_window(args.window)
    summary = summarize(
        data,
        window=window,
        url=args.url,
        model=args.model,
        timeout=args.timeout,
    )
    print(summary)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flocklog",
        description=(
            "Local, plain-text flock records: eggs, feed, molt, hens, predators, "
            "and care notes with feed cost per egg and production trends."
        ),
    )
    parser.add_argument(
        "--file",
        default=None,
        help="Path to the JSON log (default: $FLOCKLOG_FILE or ./flock.json).",
    )
    parser.add_argument("--version", action="version", version=f"flocklog {__version__}")

    sub = parser.add_subparsers(dest="command")

    init = sub.add_parser("init", help="Create a new empty flock log.")
    init.add_argument("--force", action="store_true", help="Overwrite an existing log.")
    init.set_defaults(func=cmd_init)

    hen = sub.add_parser("hen", help="Manage hens.")
    hen_sub = hen.add_subparsers(dest="hen_command")
    hen_add = hen_sub.add_parser("add", help="Add a hen with her hatch date.")
    hen_add.add_argument("name")
    hen_add.add_argument("--hatch", required=True, help="Hatch date as YYYY-MM-DD.")
    hen_add.add_argument(
        "--status", default="active", choices=["active", "retired", "lost"], help="Hen status."
    )
    hen_add.set_defaults(func=cmd_hen_add)
    hen_list = hen_sub.add_parser("list", help="List hens and ages.")
    hen_list.set_defaults(func=cmd_hen_list)

    log = sub.add_parser("log", help="Record a day of eggs, feed, molt, predators, and notes.")
    log.add_argument("date", help="Date as YYYY-MM-DD.")
    log.add_argument("--eggs", type=int, default=None, help="Eggs collected that day.")
    log.add_argument("--feed-kg", type=float, default=None, help="Feed used that day in kg.")
    log.add_argument("--molt", action="store_true", help="Mark molt observed.")
    log.add_argument("--predator", action="store_true", help="Mark a predator event.")
    log.add_argument("--note", default=None, help="Free-form note for the day.")
    log.add_argument(
        "--treatment",
        action="append",
        default=None,
        help="Treatment or care note; repeat for multiple.",
    )
    log.set_defaults(func=cmd_log)

    feed = sub.add_parser("feed", help="Manage feed purchases.")
    feed_sub = feed.add_subparsers(dest="feed_command")
    feed_add = feed_sub.add_parser("add", help="Record a feed purchase and its cost.")
    feed_add.add_argument("date", help="Purchase date as YYYY-MM-DD.")
    feed_add.add_argument("--kg", type=float, required=True, help="Weight purchased in kg.")
    feed_add.add_argument("--cost", type=float, required=True, help="Total cost paid.")
    feed_add.set_defaults(func=cmd_feed_add)

    stats = sub.add_parser("stats", help="Show production, cost, hen ages, and trend.")
    stats.add_argument("--window", type=int, default=30, help="Days to summarize (default 30).")
    stats.set_defaults(func=cmd_stats)

    export = sub.add_parser("export", help="Export the log as CSV or Markdown.")
    export.add_argument("--format", choices=["csv", "markdown"], default="markdown")
    export.add_argument("--out", default=None, help="Output path; omit to print to stdout.")
    export.add_argument("--window", type=int, default=30, help="Window for the summary section.")
    export.set_defaults(func=cmd_export)

    summ = sub.add_parser(
        "summarize",
        help="Ask an OpenAI-compatible endpoint (default local Ollama) for a trend summary.",
    )
    summ.add_argument("--window", type=int, default=30, help="Days to summarize.")
    summ.add_argument("--url", default=None, help="Base URL, default http://localhost:11434/v1")
    summ.add_argument("--model", default=None, help="Model name, default llama3.2")
    summ.add_argument("--timeout", type=int, default=60, help="Request timeout in seconds.")
    summ.set_defaults(func=cmd_summarize)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        if args.command == "hen":
            parser.parse_args(["hen", "--help"])
        if args.command == "feed":
            parser.parse_args(["feed", "--help"])
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except (StoreError, SummarizerError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
