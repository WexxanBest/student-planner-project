from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import get_current_user
from app.db.mongo import get_tasks_repo
from app.db.repositories import TaskDict, TasksRepository
from app.services.nager import fetch_nager_public_holidays, normalize_nager_item

router = APIRouter()


@router.post("/nager")
async def import_nager(
    country: Annotated[str, Query(min_length=2, max_length=2, description="ISO-2")],
    year: Annotated[int, Query(ge=1900, le=2100)],
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    try:
        raw_items = await fetch_nager_public_holidays(year, country.upper())
    except RuntimeError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Nager.Date unavailable")

    to_insert: list[TaskDict] = [normalize_nager_item(it, country.upper()) for it in raw_items]
    inserted_count, inserted_docs = await tasks.insert_many_nager(user["id"], to_insert)
    details = [
        {
            "id": d["id"],
            "title": d["title"],
            "date": d["date"],
            "type": d["type"],
        }
        for d in inserted_docs
    ]
    return {"imported": inserted_count, "skipped": len(to_insert) - inserted_count, "details": details}
