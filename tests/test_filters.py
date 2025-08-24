from datetime import date

from planner_cli.filters import filter_by_days, filter_by_keyword
from planner_cli.models import TaskEvent


def _ev(d: str, title: str) -> TaskEvent:
    return {"id": f"id_{d}", "title": title, "date": d, "type": "holiday"}


def test_filter_by_days_inclusive_bounds():
    today = date(2025, 8, 24)
    items = [
        _ev("2025-08-23", "Before"),  # before -> excluded
        _ev("2025-08-24", "Today"),   # included
        _ev("2025-08-25", "Tomorrow"),# included
        _ev("2025-08-30", "Far"),     # included with days=6
        _ev("2025-08-31", "Too far"), # excluded with days=6
    ]
    got = filter_by_days(items, 6, today=today)
    assert [e["title"] for e in got] == ["Today", "Tomorrow", "Far"]


def test_filter_by_keyword_case_insensitive():
    items = [
        _ev("2025-01-01", "National Day"),
        _ev("2025-02-01", "Labour day"),
        _ev("2025-03-01", "Something Else"),
    ]
    got = filter_by_keyword(items, "DaY")
    assert [e["title"] for e in got] == ["National Day", "Labour day"]

    # empty/no keyword returns original list
    assert filter_by_keyword(items, None) == items
