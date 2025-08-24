from __future__ import annotations

from datetime import date as date_cls
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import get_current_user
from app.db.mongo import get_tasks_repo
from app.db.repositories import TaskDict, TasksRepository
from app.models.tasks import TaskCreate, TaskOut, TaskUpdate

router = APIRouter()


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    data: TaskDict = {
        "title": payload.title,
        "date": payload.date.isoformat(),
        "type": payload.type,
        "status": "todo",
        "source": "local",
    }
    created = await tasks.create(user["id"], data)
    return TaskOut(
        id=created["id"],
        title=created["title"],
        date=date_cls.fromisoformat(created["date"]),
        type=created["type"],
        status=created["status"],
        source=created.get("source", "local"),
    )


@router.get("", response_model=list[TaskOut])
async def list_tasks(
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
    date: Optional[date_cls] = Query(default=None),
    type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
):
    docs = await tasks.list(user["id"], date_eq=date, type_eq=type, q=q)
    return [
        TaskOut(
            id=d["id"],
            title=d["title"],
            date=date_cls.fromisoformat(d["date"]),
            type=d["type"],
            status=d["status"],
            source=d.get("source", "local"),
        )
        for d in docs
    ]


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, tasks: TasksRepository = Depends(get_tasks_repo), user=Depends(get_current_user)):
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
    task_id: str,
    patch: TaskUpdate,
    tasks: TasksRepository = Depends(get_tasks_repo),
    user=Depends(get_current_user),
):
    patch_doc: dict[str, str] = {}
    if patch.title is not None:
        patch_doc["title"] = patch.title
    if patch.date is not None:
        patch_doc["date"] = patch.date.isoformat()
    if patch.type is not None:
        patch_doc["type"] = patch.type
    if patch.status is not None:
        patch_doc["status"] = patch.status

    if not patch_doc:
        # Ничего не меняем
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

    updated = await tasks.update(user["id"], task_id, patch_doc)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    return TaskOut(
        id=updated["id"],
        title=updated["title"],
        date=date_cls.fromisoformat(updated["date"]),
        type=updated["type"],
        status=updated["status"],
        source=updated.get("source", "local"),
    )


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: str, tasks: TasksRepository = Depends(get_tasks_repo), user=Depends(get_current_user)):
    ok = await tasks.delete(user["id"], task_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return None
