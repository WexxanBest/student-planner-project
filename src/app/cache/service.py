from __future__ import annotations

import json
from typing import Awaitable, Callable, Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from app.cache.keys import make_cache_key, tasks_index_key
from app.cache.redis import get_redis_from_app
from app.core.config import settings

_DEFAULT_TTL = 120
_DEFAULT_MAX_BYTES = 512 * 1024  # 512 KB


def _get_ttl(default: Optional[int] = None) -> int:
    if default is not None:
        return int(default)
    try:
        return int(getattr(settings, "CACHE_TTL_SECONDS", _DEFAULT_TTL))
    except Exception:
        return _DEFAULT_TTL


def _get_max_bytes(default: Optional[int] = None) -> int:
    if default is not None:
        return int(default)
    try:
        return int(getattr(settings, "CACHE_MAX_BYTES", _DEFAULT_MAX_BYTES))
    except Exception:
        return _DEFAULT_MAX_BYTES


async def cached_get_json(
    request: Request,
    user_id: str,
    compute: Callable[[], Awaitable[object]],
    *,
    ttl: Optional[int] = None,
    max_bytes: Optional[int] = None,
    index_name: Optional[str] = None,  # "tasks" -> индексируем ключ для последующей инвалидации
) -> Response:
    """
    Обёртка для кеширования JSON-ответов безопасных GET-запросов.
    Возвращает Response с заголовком X-Cache: HIT/MISS.
    """
    ttl_val = _get_ttl(ttl)
    max_bytes_val = _get_max_bytes(max_bytes)

    # Только GET и TTL>0
    if request.method.upper() != "GET" or ttl_val <= 0:
        data = await compute()
        return JSONResponse(content=data, headers={"X-Cache": "MISS"})

    redis = get_redis_from_app(request.app)
    key = make_cache_key(request, user_id=user_id)

    # Попытка чтения
    if redis is not None:
        try:
            raw = await redis.get(key)
        except Exception:
            raw = None
        if raw:
            try:
                packed = json.loads(raw.decode("utf-8"))
                body = packed.get("body", "")
                status = int(packed.get("status", 200))
                content_type = packed.get("content_type", "application/json")
                resp = Response(content=body, media_type=content_type, status_code=status)
                resp.headers["X-Cache"] = "HIT"
                return resp
            except Exception:
                pass  # битые данные игнорируем

    # Считаем
    data = await compute()
    resp = JSONResponse(content=data)

    # Слишком большой — не сохраняем
    body_bytes = resp.body or b""
    if max_bytes_val is not None and len(body_bytes) > max_bytes_val:
        resp.headers["X-Cache"] = "MISS"
        return resp

    # Сохраняем только успешные
    if redis is not None and resp.status_code < 400:
        try:
            packed = json.dumps(
                {
                    "status": resp.status_code,
                    "content_type": resp.media_type or "application/json",
                    "body": body_bytes.decode("utf-8"),
                }
            ).encode("utf-8")

            await redis.setex(key, ttl_val, packed)

            # Индексация ключей для /tasks
            if index_name == "tasks":
                idx = tasks_index_key(user_id)
                await redis.sadd(idx, key)
                # TTL индекса можно не ставить — очищаем вручную при инвалидации
        except Exception:
            pass

    resp.headers["X-Cache"] = "MISS"
    return resp


async def invalidate_tasks_cache(app, user_id: str) -> None:
    """Удаляет все ключи кеша списков задач для конкретного пользователя + чистит индекс."""
    redis = get_redis_from_app(app)
    if redis is None:
        return
    idx = tasks_index_key(user_id)
    try:
        members = await redis.smembers(idx)
    except Exception:
        members = set()

    if not members:
        try:
            await redis.delete(idx)
        except Exception:
            pass
        return

    try:
        async with redis.pipeline(transaction=False) as pipe:  # type: ignore[attr-defined]
            await pipe.delete(*members)  # type: ignore[misc]
            await pipe.delete(idx)
            await pipe.execute()
    except Exception:
        # В крайнем случае — best effort
        try:
            if members:
                await redis.delete(*members)  # type: ignore[misc]
            await redis.delete(idx)
        except Exception:
            pass
