from __future__ import annotations

import uuid
from typing import Any, List, Optional, Protocol

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection

UserDict = dict[str, Any]


class UsersRepository(Protocol):
    async def create(self, email: str, password_hash: str) -> UserDict: ...
    async def get_by_email(self, email: str) -> Optional[UserDict]: ...
    async def get_by_id(self, user_id: str) -> Optional[UserDict]: ...
    async def list_all(self) -> List[UserDict]: ...


class MotorUsersRepository(UsersRepository):
    def __init__(self, coll: AsyncIOMotorCollection) -> None:
        self._coll = coll

    @staticmethod
    def _to_public(doc: dict[str, Any]) -> UserDict:
        return {
            "id": str(doc["_id"]),
            "email": doc["email"],
            "password_hash": doc["password_hash"],
            "created_at": doc.get("created_at"),
        }

    async def create(self, email: str, password_hash: str) -> UserDict:
        doc = {"email": email, "password_hash": password_hash}
        res = await self._coll.insert_one(doc)
        created = await self._coll.find_one({"_id": res.inserted_id})
        if not created:
            raise RuntimeError("Failed to fetch created user")
        return self._to_public(created)

    async def get_by_email(self, email: str) -> Optional[UserDict]:
        doc = await self._coll.find_one({"email": email})
        return self._to_public(doc) if doc else None

    async def get_by_id(self, user_id: str) -> Optional[UserDict]:
        doc = await self._coll.find_one({"_id": ObjectId(user_id)})
        return self._to_public(doc) if doc else None

    async def list_all(self) -> List[UserDict]:
        cursor = self._coll.find({})
        return [self._to_public(doc) async for doc in cursor]


class InMemoryUsersRepository(UsersRepository):
    def __init__(self) -> None:
        self._by_id: dict[str, UserDict] = {}
        self._by_email: dict[str, str] = {}

    async def create(self, email: str, password_hash: str) -> UserDict:
        if email in self._by_email:
            raise ValueError("duplicate")
        uid = uuid.uuid4().hex
        doc: UserDict = {"id": uid, "email": email, "password_hash": password_hash}
        self._by_id[uid] = doc
        self._by_email[email] = uid
        return doc

    async def get_by_email(self, email: str) -> Optional[UserDict]:
        uid = self._by_email.get(email)
        return self._by_id.get(uid) if uid else None

    async def get_by_id(self, user_id: str) -> Optional[UserDict]:
        return self._by_id.get(user_id)

    async def list_all(self) -> List[UserDict]:
        return list(self._by_id.values())
