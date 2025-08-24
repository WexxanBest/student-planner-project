from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, StringConstraints

# Типы задач
AllowedType = Literal["task", "meeting", "deadline", "holiday", "news"]
AllowedStatus = Literal["todo", "done"]

# Источник данных: локальные задачи и все внешние импортеры (Часть 3 добавила два новых)
AllowedSource = Literal["local", "nager", "open-meteo", "spaceflight"]

TitleStr = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class TaskCreate(BaseModel):
    title: TitleStr
    date: date
    type: AllowedType = "task"
    # Клиент не задаёт source/status — их выставляет сервер
    # source: "local" для ручного создания задач


class TaskUpdate(BaseModel):
    title: Optional[TitleStr] = None
    date: Optional[date] = None
    type: Optional[AllowedType] = None
    status: Optional[AllowedStatus] = None
    # Менять source наружу не даём


class TaskOut(BaseModel):
    id: str
    title: str
    date: date
    type: AllowedType
    status: AllowedStatus
    source: AllowedSource = "local"
