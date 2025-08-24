from __future__ import annotations

import re
from typing import Dict

from planner_cli.models import TaskEvent

_slug_non_alnum = re.compile(r"[^a-z0-9]+")
_slug_multi_underscore = re.compile(r"_+")


def slugify(text: str, *, max_len: int = 40) -> str:
    """Convert arbitrary text into a compact lowercase slug with underscores.

    Rules:
      - lowercase
      - non-alphanumeric -> "_"
      - collapse multiple "_"
      - trim to max_len, strip leading/trailing "_"
    """
    t = text.lower()
    t = _slug_non_alnum.sub("_", t)
    t = _slug_multi_underscore.sub("_", t).strip("_")
    if len(t) > max_len:
        t = t[:max_len].rstrip("_")
    return t or "item"


def normalize_nager_item(item: Dict, country: str) -> TaskEvent:
    """Map a single Nager.Date item into TaskEvent model.

    Uses localName if present, else name.
    """
    title = str(item.get("localName") or item.get("name") or "").strip()
    if not title:
        # Fallback to a deterministic placeholder
        title = "Holiday"

    date_field = str(item.get("date") or "")
    # Keep YYYY-MM-DD (some APIs may include time, Nager returns date only)
    date_iso = date_field[:10]

    slug = slugify(title)
    country = country.upper()
    event_id = f"nager_{country}_{date_iso}_{slug}"

    return TaskEvent(id=event_id, title=title, date=date_iso, type="holiday")


def build_local_task(title: str, date_iso: str) -> TaskEvent:
    """Build a local task TaskEvent."""
    slug = slugify(title)
    event_id = f"local_{date_iso}_{slug}"
    return TaskEvent(id=event_id, title=title, date=date_iso, type="task")
