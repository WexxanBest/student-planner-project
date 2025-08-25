from __future__ import annotations

import json
from typing import Awaitable, Callable, Optional

from fastapi import Request, Response
from fastapi.responses import JSONResponse

from app.cache.redis import get_redis_from_app
from app.core.config import settings
from app.core.utils import sha256_hex, sorted_query_string

# Безопасные дефолты, если в settings нет полей (на случай старой версии config.py)
_DEFAULT_TTL = 120
_DEFAULT_MAX_BYTES = 512 * 1024  # 512 KB


def _get_ttl() -> int:
    try:
        return int(getattr(settings, "CACHE_TTL_SECONDS", _DEFAULT_TTL))
    except Exception:
        return _DEFAULT_TTL


def _get_max_bytes() -> int:
    try:
        return int(getattr(settings, "CACHE_MAX_BYTES", _DEFAULT_MAX_BYTES))
    except Exception:
        return _DEFAULT_MAX_BYTES


def make_cache_key(request: Request, *, user_id: str) -> str:
    env = str(getattr(settings, "APP_ENV", "dev"))
    q = sorted_query_string(request.query_params.multi_items())
    q_hash = sha256_hex(q)
    method = request.method.lower()
    path = request.url.path
    return f"cache:{env}:{user_id}:{method}:{path}:{q_hash}"


async def cached_get_json(
    request: Request,
    user_id: str,
    compute: Callable[[], Awaitable[object]],
    *,
    ttl: Optional[int] = None,
    max_bytes: Optional[int] = None,
) -> Response:
    """
    Обёртка для кеширования JSON-ответов безопасных GET-запросов.
    Возвращает Response с заголовком X-Cache: HIT/MISS.
    - Кеш только для GET.
    - Ответы с ошибками (>=400) и слишком большие ответы не сохраняются.
    - Если Redis не инициализирован — кеш прозрачно отключается.
    """
    ttl = _get_ttl() if ttl is None else ttl
    max_bytes = _get_max_bytes() if max_bytes is None else max_bytes

    # Кеш выключен или не GET — просто выполняем вычисление
    if request.method.upper() != "GET" or ttl <= 0:
        data = await compute()
        return JSONResponse(content=data, headers={"X-Cache": "MISS"})

    key = make_cache_key(request, user_id=user_id)
    redis = get_redis_from_app(request.app)

    # Попытка чтения из кеша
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
                # битые данные — игнорируем, посчитаем заново
                pass

    # Нет кеша — считаем
    data = await compute()
    resp = JSONResponse(content=data)

    # Лимит размера
    body_bytes = resp.body or b""
    if max_bytes is not None and len(body_bytes) > max_bytes:
        resp.headers["X-Cache"] = "MISS"
        return resp

    # Сохраняем только успешные ответы
    if redis is not None and resp.status_code < 400:
        try:
            packed = json.dumps(
                {
                    "status": resp.status_code,
                    "content_type": resp.media_type or "application/json",
                    "body": body_bytes.decode("utf-8"),
                }
            ).encode("utf-8")
            await redis.setex(key, ttl, packed)
        except Exception:
            # Не ломаем ответ, если Redis недоступен
            pass

    resp.headers["X-Cache"] = "MISS"
    return resp
