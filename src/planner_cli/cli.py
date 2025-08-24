from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List

from planner_cli.filters import filter_by_days, filter_by_keyword
from planner_cli.io import merge_events, read_events, write_events
from planner_cli.models import TaskEvent
from planner_cli.nager_client import NagerClientError, fetch_public_holidays
from planner_cli.normalize import build_local_task, normalize_nager_item


def _valid_date_ymd(value: str) -> str:
    try:
        # Validate format; return normalized YYYY-MM-DD
        dt = datetime.strptime(value, "%Y-%m-%d").date()
        return dt.isoformat()
    except ValueError as e:
        raise argparse.ArgumentTypeError("expected YYYY-MM-DD") from e


def cmd_fetch_holidays(args: argparse.Namespace) -> int:
    country = args.country.upper()
    year = int(args.year)
    out = Path(args.out)

    try:
        raw = fetch_public_holidays(year=year, country=country, timeout=10)
    except NagerClientError as e:
        # Code 1: network/HTTP, Code 2: JSON/schema/empty
        print(e.message, file=sys.stderr)
        return int(e.code)

    # Normalize
    normalized: List[TaskEvent] = [normalize_nager_item(item, country) for item in raw]

    # Filters
    items = normalized
    if args.days is not None:
        items = filter_by_days(items, int(args.days))
    if args.keyword:
        items = filter_by_keyword(items, args.keyword)

    try:
        existing = read_events(out)
    except ValueError:
        print("ERROR: Invalid JSON in existing output file", file=sys.stderr)
        return 2

    merged, added, skipped = merge_events(existing, items)
    write_events(out, merged)

    print(
        f"OK: Imported={len(items)}, Added={added}, Skipped={skipped}, Saved='{str(out)}'"
    )
    return 0


def cmd_add_local(args: argparse.Namespace) -> int:
    title: str = args.title.strip()
    if not title:
        print("ERROR: --title must be non-empty", file=sys.stderr)
        return 3

    date_iso: str = _valid_date_ymd(args.date)
    today = date.today()
    if datetime.strptime(date_iso, "%Y-%m-%d").date() < today:
        print("ERROR: Invalid --date, expected YYYY-MM-DD >= today", file=sys.stderr)
        return 3

    out = Path(args.out)
    try:
        existing = read_events(out)
    except ValueError:
        print("ERROR: Invalid JSON in existing output file", file=sys.stderr)
        return 2

    task = build_local_task(title, date_iso)
    merged, added, skipped = merge_events(existing, [task])
    write_events(out, merged)

    print(
        f"OK: Imported=0, Added={added}, Skipped={skipped}, Saved='{str(out)}'"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="planner_cli",
        description="Student Planner CLI (Part 1): import holidays and manage local tasks.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # fetch-holidays
    p_fetch = sub.add_parser("fetch-holidays", help="Import Nager.Date holidays")
    p_fetch.add_argument("--country", required=True, help="ISO-2 country code, e.g. RU, US")
    p_fetch.add_argument("--year", required=True, type=int, help="Year, e.g. 2025")
    p_fetch.add_argument("--days", type=int, help="Keep only next N days from today")
    p_fetch.add_argument("--keyword", help="Filter by keyword in title (case-insensitive)")
    p_fetch.add_argument("--out", default="data/tasks.json", help="Output JSON path")
    p_fetch.set_defaults(func=cmd_fetch_holidays)

    # add-local
    p_add = sub.add_parser("add-local", help="Add a local task")
    p_add.add_argument("--title", required=True, help="Task title")
    p_add.add_argument("--date", required=True, type=_valid_date_ymd, help="YYYY-MM-DD (>= today)")
    p_add.add_argument("--out", default="data/tasks.json", help="Output JSON path")
    p_add.set_defaults(func=cmd_add_local)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    rc = args.func(args)
    sys.exit(rc)
