from __future__ import annotations

from fastapi import Request

from app.core.config import settings
from app.core.utils import sha256_hex, sorted_query_string


def make_cache_key(request: Request, *, user_id: str) -> str:
    env = str(settings.APP_ENV)
    q = sorted_query_string(request.query_params.multi_items())
    q_hash = sha256_hex(q)
    method = request.method.lower()
    path = request.url.path
    return f"cache:{env}:{user_id}:{method}:{path}:{q_hash}"


def tasks_index_key(user_id: str) -> str:
    env = str(settings.APP_ENV)
    return f"cache_index:{env}:{user_id}:tasks"
