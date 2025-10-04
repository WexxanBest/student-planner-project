from __future__ import annotations

from datetime import date as date_cls
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status

from app.cache.service import cached_get_json, invalidate_tasks_cache
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.di import get_tasks_repo
from app.models.tasks import TaskCreate, TaskOut, TaskUpdate
from app.repositories import TaskDict, TasksRepository, UserDict

router = APIRouter()


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    request: Request,
    payload: TaskCreate,
    background_tasks: BackgroundTasks,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user: UserDict = Depends(get_current_user),
) -> TaskOut:
    data: TaskDict = {
        "title": payload.title,
        "date": payload.date.isoformat(),
        "type": payload.type,
        "status": "todo",
        "source": "local",
    }
    created = await tasks.create(user["id"], data)
    background_tasks.add_task(invalidate_tasks_cache, request.app, user["id"])
    return TaskOut(
        id=created["id"],
        title=created["title"],
        date=date_cls.fromisoformat(created["date"]),
        type=created["type"],
        status=created["status"],
        source=created.get("source", "local"),
    )


@router.get("", response_model=List[TaskOut])
async def list_tasks(
    request: Request,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user: UserDict = Depends(get_current_user),
    date: Optional[date_cls] = Query(default=None),
    type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
):
    async def _compute() -> list[dict]:
        docs = await tasks.list(user["id"], date_eq=date, type_eq=type, q=q)
        return [
            {
                "id": d["id"],
                "title": d["title"],
                "date": d["date"],
                "type": d["type"],
                "status": d["status"],
                "source": d.get("source", "local"),
            }
            for d in docs
        ]

    return await cached_get_json(
        request,
        user["id"],
        _compute,
        ttl=settings.CACHE_TTL_TASKS,
        index_name="tasks",
    )


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: str,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user: UserDict = Depends(get_current_user),
) -> TaskOut:
    doc = await tasks.get(user["id"], task_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskOut(
        id=doc["id"],
        title=doc["title"],
        date=date_cls.fromisoformat(doc["date"]),
        type=doc["type"],
        status=doc["status"],
        source=doc.get("source", "local"),
    )


@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(
    request: Request,
    task_id: str,
    patch: TaskUpdate,
    background_tasks: BackgroundTasks,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user: UserDict = Depends(get_current_user),
) -> TaskOut:
    patch_doc: dict[str, str] = {}
    if patch.title is not None:
        patch_doc["title"] = patch.title
    if patch.date is not None:
        patch_doc["date"] = patch.date.isoformat()
    if patch.type is not None:
        patch_doc["type"] = patch.type
    if patch.status is not None:
        patch_doc["status"] = patch.status

    updated = await tasks.update(user["id"], task_id, patch_doc)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    background_tasks.add_task(invalidate_tasks_cache, request.app, user["id"])

    return TaskOut(
        id=updated["id"],
        title=updated["title"],
        date=date_cls.fromisoformat(updated["date"]),
        type=updated["type"],
        status=updated["status"],
        source=updated.get("source", "local"),
    )


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def delete_task(
    request: Request,
    task_id: str,
    background_tasks: BackgroundTasks,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user: UserDict = Depends(get_current_user),
) -> Response:
    ok = await tasks.delete(user["id"], task_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    background_tasks.add_task(invalidate_tasks_cache, request.app, user["id"])

    return Response(status_code=status.HTTP_204_NO_CONTENT)
