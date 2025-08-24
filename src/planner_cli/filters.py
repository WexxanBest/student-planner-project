from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable, List

from planner_cli.models import TaskEvent


def _parse_date(d: str) -> date:
    return datetime.strptime(d, "%Y-%m-%d").date()


def filter_by_days(items: Iterable[TaskEvent], days: int, *, today: date | None = None) -> List[TaskEvent]:
    """Keep events with date in [today, today+days], inclusive."""
    if today is None:
        today = date.today()
    limit = today + timedelta(days=days)
    result: List[TaskEvent] = []
    for it in items:
        dt = _parse_date(it["date"])
        if today <= dt <= limit:
            result.append(it)
    return result


def filter_by_keyword(items: Iterable[TaskEvent], keyword: str | None) -> List[TaskEvent]:
    """Case-insensitive substring filter by title. If keyword falsy -> return original list."""
    if not keyword:
        return list(items)
    kw = keyword.lower()
    return [it for it in items if kw in it["title"].lower()]
