from __future__ import annotations

import hashlib
from typing import Iterable, Tuple, Optional
from urllib.parse import urlencode

from fastapi import Request

from app.core.security import decode_token


def sorted_query_string(pairs: Iterable[Tuple[str, str]]) -> str:
    """Возвращает нормализованную строку query: отсортированные key=value, URL-encoded."""
    # Сортируем по (key, value) стабильно
    sorted_pairs = sorted((k, v) for k, v in pairs)
    return urlencode(sorted_pairs, doseq=True, safe=":/")  # дозв. ":" и "/" для читабельности


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def user_id_from_request(request: Request) -> str:
    """Пытается извлечь user_id из Authorization: Bearer <jwt>. При ошибке — 'anon'."""
    auth = request.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        return "anon"
    token = auth.split(" ", 1)[1].strip()
    try:
        payload = decode_token(token)
        if payload and "sub" in payload:
            return str(payload["sub"])
    except Exception:
        pass
    return "anon"
