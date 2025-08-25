from __future__ import annotations

from typing import Optional

from fastapi import FastAPI
from redis.asyncio import Redis

from app.core.config import settings

REDIS_CLIENT_KEY = "redis_client"


async def init_redis(app: FastAPI) -> None:
    """Инициализирует Redis-клиент и кладёт в app.state. Пустой URL => кеш выключен."""
    if not settings.REDIS_URL:
        return
    client = Redis.from_url(settings.REDIS_URL, decode_responses=False)  # bytes in/out
    # Лёгкий healthcheck
    try:
        await client.ping()
    except Exception:
        # если не можем подключиться — считаем кеш выключенным
        return
    setattr(app.state, REDIS_CLIENT_KEY, client)


async def close_redis(app: FastAPI) -> None:
    client: Optional[Redis] = getattr(app.state, REDIS_CLIENT_KEY, None)
    if client:
        await client.aclose()


def get_redis_from_app(app: FastAPI) -> Optional[Redis]:
    return getattr(app.state, REDIS_CLIENT_KEY, None)

def get_redis(app: FastAPI) -> Optional[Redis]:
    """
    Возвращает инстанс Redis из app.state, если он установлен в тестах
    (fakeredis) или при инициализации приложения.
    """
    return getattr(app.state, REDIS_CLIENT_KEY, None)
