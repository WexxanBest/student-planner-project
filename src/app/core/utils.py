from __future__ import annotations

import hashlib
import urllib.parse
from contextvars import ContextVar
from typing import Iterable, Tuple


# ---- query utils ----
def sorted_query_string(items: Iterable[Tuple[str, str]]) -> str:
    """Стабильно сортируем query-пары key=value и кодируем как в URL."""
    pairs = sorted((k, v) for k, v in items)
    return "&".join(f"{urllib.parse.quote_plus(k)}={urllib.parse.quote_plus(v)}" for k, v in pairs)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ---- logging context ----
_request_id_var: ContextVar[str] = ContextVar("request_id", default="")
_user_id_var: ContextVar[str] = ContextVar("user_id", default="anon")


def set_request_context(request_id: str, user_id: str) -> None:
    _request_id_var.set(request_id or "")
    _user_id_var.set(user_id or "anon")


def get_request_id() -> str:
    return _request_id_var.get()


def get_user_id() -> str:
    return _user_id_var.get()
