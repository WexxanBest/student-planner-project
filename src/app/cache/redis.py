from __future__ import annotations

from typing import Optional

from fastapi import FastAPI
from redis.asyncio import Redis

from app.core.di import REDIS_CLIENT_KEY, get_redis_from_app as _get_from_app


def get_redis_from_app(app: FastAPI) -> Optional[Redis]:
    return _get_from_app(app)


def get_redis(app: FastAPI) -> Optional[Redis]:
    return _get_from_app(app)


__all__ = ["get_redis_from_app", "get_redis", "REDIS_CLIENT_KEY"]
