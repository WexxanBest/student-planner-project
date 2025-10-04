from __future__ import annotations

import logging
from typing import Optional

from fastapi import Request
from fastapi import FastAPI
from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection, AsyncIOMotorDatabase
from redis.asyncio import Redis

from app.core.config import settings
from app.core.http import create_http_client
from app.repositories.tasks_repo import MotorTasksRepository, TasksRepository
from app.repositories.users_repo import MotorUsersRepository, UsersRepository

logger = logging.getLogger("app.di")

MONGO_CLIENT_KEY = "mongo_client"
MONGO_DB_KEY = "mongo_db"
REDIS_CLIENT_KEY = "redis_client"
HTTP_CLIENT_KEY = "http_client"


async def init_dependencies(app: FastAPI) -> None:
    mongo_client: Optional[AsyncIOMotorClient] = None
    if not settings.DISABLE_MONGO_STARTUP:
        mongo_client = AsyncIOMotorClient(settings.MONGO_DSN)
        mongo_db = mongo_client[settings.MONGO_DB]
        setattr(app.state, MONGO_CLIENT_KEY, mongo_client)
        setattr(app.state, MONGO_DB_KEY, mongo_db)
        await _ensure_mongo_indexes(mongo_db)
        logger.info("MongoDB connection initialised")
    else:
        setattr(app.state, MONGO_CLIENT_KEY, None)
        setattr(app.state, MONGO_DB_KEY, None)

    if not settings.DISABLE_REDIS_STARTUP and settings.REDIS_URL:
        redis = Redis.from_url(settings.REDIS_URL, decode_responses=False)
        try:
            await redis.ping()
        except Exception:  # pragma: no cover - logging path
            logger.warning("Redis ping failed; disabling cache client", exc_info=True)
            await redis.aclose()
            setattr(app.state, REDIS_CLIENT_KEY, None)
        else:
            setattr(app.state, REDIS_CLIENT_KEY, redis)
            logger.info("Redis connection initialised")
    else:
        setattr(app.state, REDIS_CLIENT_KEY, None)

    http_client = create_http_client()
    setattr(app.state, HTTP_CLIENT_KEY, http_client)
    logger.info("HTTP client initialised")


async def shutdown_dependencies(app: FastAPI) -> None:
    http_client: Optional[AsyncClient] = getattr(app.state, HTTP_CLIENT_KEY, None)
    if http_client is not None:
        await http_client.aclose()
        setattr(app.state, HTTP_CLIENT_KEY, None)

    redis: Optional[Redis] = getattr(app.state, REDIS_CLIENT_KEY, None)
    if redis is not None:
        await redis.aclose()
        setattr(app.state, REDIS_CLIENT_KEY, None)

    mongo_client: Optional[AsyncIOMotorClient] = getattr(app.state, MONGO_CLIENT_KEY, None)
    if mongo_client is not None:
        mongo_client.close()
        setattr(app.state, MONGO_CLIENT_KEY, None)
        setattr(app.state, MONGO_DB_KEY, None)


async def _ensure_mongo_indexes(db: AsyncIOMotorDatabase) -> None:
    await db["users"].create_index("email", unique=True)
    await db["tasks"].create_index([("user_id", 1), ("date", 1)])
    await db["tasks"].create_index([("user_id", 1), ("type", 1)])
    await db["tasks"].create_index([("user_id", 1), ("meta.source_id", 1)], unique=True, sparse=True)
    await db["tasks"].create_index([("status", 1), ("archived", 1)])


def _require_state(app: FastAPI, key: str) -> object:
    value = getattr(app.state, key, None)
    if value is None:
        raise RuntimeError(f"Resource '{key}' is not initialised")
    return value


def get_mongo_client(request: Request) -> AsyncIOMotorClient:
    return get_mongo_client_from_app(request.app)


def get_mongo_client_from_app(app: FastAPI) -> AsyncIOMotorClient:
    client = _require_state(app, MONGO_CLIENT_KEY)
    assert isinstance(client, AsyncIOMotorClient)
    return client


def get_mongo_db(request: Request) -> AsyncIOMotorDatabase:
    return get_mongo_db_from_app(request.app)


def get_mongo_db_from_app(app: FastAPI) -> AsyncIOMotorDatabase:
    db = _require_state(app, MONGO_DB_KEY)
    assert isinstance(db, AsyncIOMotorDatabase)
    return db


def get_redis(request: Request) -> Optional[Redis]:
    value = getattr(request.app.state, REDIS_CLIENT_KEY, None)
    if value is None:
        return None
    assert isinstance(value, Redis)
    return value


def get_redis_from_app(app: FastAPI) -> Optional[Redis]:
    value = getattr(app.state, REDIS_CLIENT_KEY, None)
    if value is None:
        return None
    assert isinstance(value, Redis)
    return value


def get_http_client(request: Request) -> AsyncClient:
    return get_http_client_from_app(request.app)


def get_http_client_from_app(app: FastAPI) -> AsyncClient:
    client = getattr(app.state, HTTP_CLIENT_KEY, None)
    if client is None:
        client = create_http_client()
        setattr(app.state, HTTP_CLIENT_KEY, client)
    assert isinstance(client, AsyncClient)
    return client


def _repo_override(app: FastAPI, attr: str) -> object | None:
    return getattr(app.state, attr, None)


def get_users_repo(request: Request) -> UsersRepository:
    override = _repo_override(request.app, "users_repo_override")
    if override is not None:
        return override  # type: ignore[return-value]
    db = get_mongo_db_from_app(request.app)
    return MotorUsersRepository(db["users"])


def get_users_repo_from_app(app: FastAPI) -> UsersRepository:
    override = _repo_override(app, "users_repo_override")
    if override is not None:
        return override  # type: ignore[return-value]
    db = get_mongo_db_from_app(app)
    return MotorUsersRepository(db["users"])


def get_tasks_repo(request: Request) -> TasksRepository:
    override = _repo_override(request.app, "tasks_repo_override")
    if override is not None:
        return override  # type: ignore[return-value]
    db = get_mongo_db_from_app(request.app)
    return MotorTasksRepository(_get_tasks_collection(db))


def get_tasks_repo_from_app(app: FastAPI) -> TasksRepository:
    override = _repo_override(app, "tasks_repo_override")
    if override is not None:
        return override  # type: ignore[return-value]
    db = get_mongo_db_from_app(app)
    return MotorTasksRepository(_get_tasks_collection(db))


def _get_tasks_collection(db: AsyncIOMotorDatabase) -> AsyncIOMotorCollection:
    return db["tasks"]


