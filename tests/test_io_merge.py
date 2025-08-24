from pathlib import Path

from planner_cli.io import merge_events, read_events, write_events
from planner_cli.models import TaskEvent


def test_merge_adds_and_skips_duplicates():
    existing: list[TaskEvent] = [
        {"id": "a", "title": "A", "date": "2025-01-01", "type": "holiday"}
    ]
    new_items: list[TaskEvent] = [
        {"id": "a", "title": "A-dup", "date": "2025-01-01", "type": "holiday"},
        {"id": "b", "title": "B", "date": "2025-01-02", "type": "holiday"},
    ]
    merged, added, skipped = merge_events(existing, new_items)
    assert added == 1
    assert skipped == 1
    assert [e["id"] for e in merged] == ["a", "b"]


def test_read_write_roundtrip(tmp_path: Path):
    path = tmp_path / "data" / "tasks.json"
    events: list[TaskEvent] = [
        {"id": "x", "title": "X", "date": "2025-01-01", "type": "task"}
    ]
    write_events(path, events)
    loaded = read_events(path)
    assert loaded == events
