from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable, List, Optional, Protocol, Tuple

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection

TaskDict = dict[str, Any]

ALLOWED_TYPES = {"task", "meeting", "deadline", "holiday", "news"}
ALLOWED_STATUS = {"todo", "done"}


class TasksRepository(Protocol):
    async def create(self, user_id: str, data: TaskDict) -> TaskDict: ...
    async def get(self, user_id: str, task_id: str) -> Optional[TaskDict]: ...
    async def list(
        self,
        user_id: str,
        *,
        date_eq: Optional[date] = None,
        type_eq: Optional[str] = None,
        q: Optional[str] = None,
    ) -> List[TaskDict]: ...
    async def update(self, user_id: str, task_id: str, patch: dict[str, Any]) -> Optional[TaskDict]: ...
    async def delete(self, user_id: str, task_id: str) -> bool: ...
    async def insert_many_with_source_id(self, user_id: str, items: List[TaskDict]) -> tuple[int, List[TaskDict]]: ...
    async def insert_many_nager(self, user_id: str, items: List[TaskDict]) -> tuple[int, List[TaskDict]]: ...
    async def find_due_for_reminder(self, *, now: datetime, lookahead: timedelta) -> List[TaskDict]: ...
    async def mark_reminded(self, user_id: str, task_id: str, reminded_at: datetime) -> Optional[TaskDict]: ...
    async def cleanup_done(self, *, older_than: datetime) -> tuple[int, List[str]]: ...


def _ensure_meta(data: TaskDict) -> dict[str, Any]:
    meta = dict(data.get("meta") or {})
    if "reminded_at" not in meta:
        meta.setdefault("reminded_at", None)
    return meta


def _normalize_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _compute_remind_at(meta: dict[str, Any]) -> Optional[datetime]:
    remind_at = _normalize_datetime(meta.get("remind_at"))
    if remind_at:
        return remind_at

    due_at = _normalize_datetime(meta.get("due_at"))
    if due_at is None:
        return None
    try:
        before_min = int(meta.get("remind_before_min", 0))
    except (TypeError, ValueError):
        before_min = 0
    return due_at - timedelta(minutes=before_min)


class MotorTasksRepository(TasksRepository):
    def __init__(self, coll: AsyncIOMotorCollection) -> None:
        self._coll = coll

    @staticmethod
    def _to_public(doc: dict[str, Any]) -> TaskDict:
        meta = dict(doc.get("meta") or {})
        return {
            "id": str(doc["_id"]),
            "user_id": str(doc["user_id"]),
            "title": doc["title"],
            "date": doc["date"],
            "type": doc["type"],
            "status": doc["status"],
            "source": doc.get("source", "local"),
            "meta": meta,
            "archived": bool(doc.get("archived", False)),
        }

    async def create(self, user_id: str, data: TaskDict) -> TaskDict:
        doc = {
            "user_id": ObjectId(user_id),
            "title": data["title"],
            "date": data["date"],
            "type": data.get("type", "task"),
            "status": data.get("status", "todo"),
            "source": data.get("source", "local"),
            "meta": _ensure_meta(data),
            "archived": bool(data.get("archived", False)),
        }
        res = await self._coll.insert_one(doc)
        inserted = await self._coll.find_one({"_id": res.inserted_id})
        if not inserted:
            raise RuntimeError("Failed to fetch inserted task")
        return self._to_public(inserted)

    async def get(self, user_id: str, task_id: str) -> Optional[TaskDict]:
        doc = await self._coll.find_one(
            {"_id": ObjectId(task_id), "user_id": ObjectId(user_id), "archived": {"$ne": True}}
        )
        return self._to_public(doc) if doc else None

    async def list(
        self,
        user_id: str,
        *,
        date_eq: Optional[date] = None,
        type_eq: Optional[str] = None,
        q: Optional[str] = None,
    ) -> List[TaskDict]:
        query: dict[str, Any] = {"user_id": ObjectId(user_id), "archived": {"$ne": True}}
        if date_eq:
            query["date"] = date_eq.isoformat()
        if type_eq:
            query["type"] = type_eq
        if q:
            query["title"] = {"$regex": re.escape(q), "$options": "i"}
        cursor = self._coll.find(query).sort("date", 1)
        return [self._to_public(d) async for d in cursor]

    async def update(self, user_id: str, task_id: str, patch: dict[str, Any]) -> Optional[TaskDict]:
        patch_doc = dict(patch)
        if "meta" in patch_doc:
            patch_doc["meta"] = _ensure_meta({"meta": patch_doc["meta"]})
        res = await self._coll.find_one_and_update(
            {"_id": ObjectId(task_id), "user_id": ObjectId(user_id), "archived": {"$ne": True}},
            {"$set": patch_doc},
            return_document=True,
        )
        return self._to_public(res) if res else None

    async def delete(self, user_id: str, task_id: str) -> bool:
        res = await self._coll.delete_one({"_id": ObjectId(task_id), "user_id": ObjectId(user_id)})
        return res.deleted_count == 1

    async def insert_many_with_source_id(self, user_id: str, items: List[TaskDict]) -> tuple[int, List[TaskDict]]:
        if not items:
            return 0, []
        inserted: List[TaskDict] = []
        prepared = []
        for it in items:
            doc = dict(it)
            doc["user_id"] = ObjectId(user_id)
            doc["meta"] = _ensure_meta(doc)
            doc["archived"] = bool(doc.get("archived", False))
            prepared.append(doc)
        for it in prepared:
            source_id = it.get("meta", {}).get("source_id")
            if not source_id:
                continue
            res = await self._coll.update_one(
                {"user_id": it["user_id"], "meta.source_id": source_id},
                {"$setOnInsert": it},
                upsert=True,
            )
            if res.upserted_id:
                doc = await self._coll.find_one({"_id": res.upserted_id})
                if doc:
                    inserted.append(self._to_public(doc))
        return len(inserted), inserted

    async def insert_many_nager(self, user_id: str, items: List[TaskDict]) -> tuple[int, List[TaskDict]]:
        return await self.insert_many_with_source_id(user_id, items)

    async def find_due_for_reminder(self, *, now: datetime, lookahead: timedelta) -> List[TaskDict]:
        upper_bound = now + lookahead
        cursor = self._coll.find({"archived": {"$ne": True}, "status": {"$ne": "done"}})
        due: List[TaskDict] = []
        async for raw in cursor:
            task = self._to_public(raw)
            meta = task.get("meta") or {}
            if meta.get("reminded_at"):
                continue
            remind_at = _compute_remind_at(meta)
            if not remind_at:
                continue
            if remind_at < now or remind_at > upper_bound:
                continue
            task["meta"] = dict(meta)
            task["meta"]["remind_at"] = remind_at.astimezone(timezone.utc).isoformat()
            due.append(task)
        return due

    async def mark_reminded(self, user_id: str, task_id: str, reminded_at: datetime) -> Optional[TaskDict]:
        reminded_iso = reminded_at.astimezone(timezone.utc).isoformat()
        res = await self._coll.find_one_and_update(
            {"_id": ObjectId(task_id), "user_id": ObjectId(user_id)},
            {"$set": {"meta.reminded_at": reminded_iso}},
            return_document=True,
        )
        return self._to_public(res) if res else None

    async def cleanup_done(self, *, older_than: datetime) -> tuple[int, List[str]]:
        threshold_date = older_than.date().isoformat()
        cursor = self._coll.find({"archived": {"$ne": True}, "status": "done"})
        stale_ids: List[ObjectId] = []
        affected_users: set[str] = set()
        async for doc in cursor:
            meta = doc.get("meta") or {}
            completed_at = _normalize_datetime(meta.get("completed_at"))
            if completed_at is None:
                try:
                    completed_at = datetime.fromisoformat(f"{doc['date']}T00:00:00")
                except Exception:
                    completed_at = None
            if completed_at is not None:
                completed_at = completed_at if completed_at.tzinfo else completed_at.replace(tzinfo=timezone.utc)
            if completed_at is not None and completed_at > older_than:
                continue
            if completed_at is None and doc.get("date", "") > threshold_date:
                continue
            stale_ids.append(doc["_id"])
            affected_users.add(str(doc["user_id"]))
        if not stale_ids:
            return 0, []
        archived_at = datetime.now(timezone.utc).isoformat()
        await self._coll.update_many(
            {"_id": {"$in": stale_ids}},
            {"$set": {"archived": True, "meta.archived_at": archived_at}},
        )
        return len(stale_ids), sorted(affected_users)


class InMemoryTasksRepository(TasksRepository):
    def __init__(self) -> None:
        self._items: dict[str, TaskDict] = {}

    def _clone(self, doc: TaskDict) -> TaskDict:
        item = dict(doc)
        item["meta"] = dict(doc.get("meta") or {})
        return item

    async def create(self, user_id: str, data: TaskDict) -> TaskDict:
        tid = uuid.uuid4().hex
        doc: TaskDict = {
            "id": tid,
            "user_id": user_id,
            "title": data["title"],
            "date": data["date"],
            "type": data.get("type", "task"),
            "status": data.get("status", "todo"),
            "source": data.get("source", "local"),
            "meta": _ensure_meta(data),
            "archived": bool(data.get("archived", False)),
        }
        self._items[tid] = doc
        return self._clone(doc)

    async def get(self, user_id: str, task_id: str) -> Optional[TaskDict]:
        doc = self._items.get(task_id)
        if not doc or doc["user_id"] != user_id or doc.get("archived"):
            return None
        return self._clone(doc)

    async def list(
        self,
        user_id: str,
        *,
        date_eq: Optional[date] = None,
        type_eq: Optional[str] = None,
        q: Optional[str] = None,
    ) -> List[TaskDict]:
        items: Iterable[TaskDict] = [d for d in self._items.values() if d["user_id"] == user_id and not d.get("archived")]
        if date_eq:
            items = [d for d in items if d["date"] == date_eq.isoformat()]
        if type_eq:
            items = [d for d in items if d["type"] == type_eq]
        if q:
            items = [d for d in items if q.lower() in d["title"].lower()]
        return [self._clone(d) for d in sorted(items, key=lambda x: x["date"])]

    async def update(self, user_id: str, task_id: str, patch: dict[str, Any]) -> Optional[TaskDict]:
        doc = self._items.get(task_id)
        if not doc or doc["user_id"] != user_id or doc.get("archived"):
            return None
        if "meta" in patch:
            doc["meta"] = _ensure_meta({"meta": patch["meta"]})
        doc.update({k: v for k, v in patch.items() if k != "meta"})
        return self._clone(doc)

    async def delete(self, user_id: str, task_id: str) -> bool:
        doc = self._items.get(task_id)
        if not doc or doc["user_id"] != user_id:
            return False
        del self._items[task_id]
        return True

    async def insert_many_with_source_id(self, user_id: str, items: List[TaskDict]) -> tuple[int, List[TaskDict]]:
        existing_source_ids = {
            d.get("meta", {}).get("source_id")
            for d in self._items.values()
            if d["user_id"] == user_id and d.get("meta")
        }
        inserted: List[TaskDict] = []
        for it in items:
            meta = _ensure_meta(it)
            source_id = meta.get("source_id")
            if not source_id or source_id in existing_source_ids:
                continue
            created = await self.create(user_id, {**it, "meta": meta})
            inserted.append(created)
            existing_source_ids.add(source_id)
        return len(inserted), inserted

    async def insert_many_nager(self, user_id: str, items: List[TaskDict]) -> tuple[int, List[TaskDict]]:
        return await self.insert_many_with_source_id(user_id, items)

    async def find_due_for_reminder(self, *, now: datetime, lookahead: timedelta) -> List[TaskDict]:
        upper = now + lookahead
        due: List[TaskDict] = []
        for doc in self._items.values():
            if doc.get("archived") or doc["status"] == "done":
                continue
            meta = doc.get("meta") or {}
            if meta.get("reminded_at"):
                continue
            remind_at = _compute_remind_at(meta)
            if not remind_at:
                continue
            if remind_at < now or remind_at > upper:
                continue
            clone = self._clone(doc)
            clone["meta"]["remind_at"] = remind_at.astimezone(timezone.utc).isoformat()
            due.append(clone)
        return due

    async def mark_reminded(self, user_id: str, task_id: str, reminded_at: datetime) -> Optional[TaskDict]:
        doc = self._items.get(task_id)
        if not doc or doc["user_id"] != user_id:
            return None
        meta = doc.setdefault("meta", {})
        meta["reminded_at"] = reminded_at.astimezone(timezone.utc).isoformat()
        return self._clone(doc)

    async def cleanup_done(self, *, older_than: datetime) -> tuple[int, List[str]]:
        threshold_date = older_than.date().isoformat()
        affected: set[str] = set()
        removed = 0
        for doc in list(self._items.values()):
            if doc.get("archived") or doc["status"] != "done":
                continue
            meta = doc.get("meta") or {}
            completed_at = _normalize_datetime(meta.get("completed_at"))
            if completed_at is None:
                try:
                    completed_at = datetime.fromisoformat(f"{doc['date']}T00:00:00")
                except Exception:
                    completed_at = None
            if completed_at is not None and completed_at > older_than:
                continue
            if completed_at is None and doc.get("date", "") > threshold_date:
                continue
            doc["archived"] = True
            meta["archived_at"] = datetime.now(timezone.utc).isoformat()
            affected.add(doc["user_id"])
            removed += 1
        return removed, sorted(affected)
