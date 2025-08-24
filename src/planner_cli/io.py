from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple

from planner_cli.models import TaskEvent


def read_events(path: Path) -> List[TaskEvent]:
    """Read events JSON array. If file doesn't exist -> empty list.

    Raises:
        ValueError: if JSON is invalid or not a list of dicts with required keys.
    """
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError("Invalid JSON in output file") from e

    if not isinstance(raw, list):
        raise ValueError("Invalid JSON schema in output file")

    result: List[TaskEvent] = []
    for obj in raw:
        if not isinstance(obj, dict):
            raise ValueError("Invalid JSON schema in output file")
        # lenient: only keep known fields if present
        ev = TaskEvent(
            id=str(obj.get("id", "")),
            title=str(obj.get("title", "")),
            date=str(obj.get("date", "")),
            type=str(obj.get("type", "")),  # type: ignore[typeddict-item]
        )
        result.append(ev)
    return result


def write_events(path: Path, events: List[TaskEvent]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False, indent=2)


def merge_events(existing: List[TaskEvent], new_items: List[TaskEvent]) -> Tuple[List[TaskEvent], int, int]:
    """Merge with dedup by 'id'.

    Returns:
        (merged_list, added_count, skipped_dups_count)
    """
    seen = {e["id"] for e in existing}
    merged = list(existing)
    added = 0
    skipped = 0
    for it in new_items:
        if it["id"] in seen:
            skipped += 1
            continue
        merged.append(it)
        seen.add(it["id"])
        added += 1
    return merged, added, skipped
