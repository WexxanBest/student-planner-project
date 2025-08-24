from __future__ import annotations

from typing import Literal, TypedDict

AllowedType = Literal["holiday", "task", "meeting", "deadline", "news"]


class TaskEvent(TypedDict):
    """Unified event/task model persisted to JSON."""
    id: str
    title: str
    date: str  # YYYY-MM-DD
    type: AllowedType


NAGER_BASE_URL = "https://date.nager.at/api/v3/PublicHolidays"
