from __future__ import annotations

import logging
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from jose import JWTError, jwt

from app.core.config import settings
from app.core.utils import set_request_context

request_logger = logging.getLogger("request")     # для совместимости с тестом части 4 (plain-строка)
http_logger = logging.getLogger("app.http")       # структурированные JSON-логи


class RequestIdMiddleware:
    """Проставляет X-Request-Id, извлекает user_id из JWT и логирует запрос."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive=receive)
        start = time.perf_counter()

        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        user_id = "anon"

        # Пытаемся извлечь sub из Bearer
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth.split(" ", 1)[1].strip()
            try:
                payload = jwt.decode(
                    token,
                    settings.JWT_SECRET,
                    algorithms=[settings.JWT_ALG],
                    options={"verify_aud": False},
                )
                sub = payload.get("sub")
                if isinstance(sub, str):
                    user_id = sub
            except JWTError:
                user_id = "anon"

        # Обновим контекст логов
        set_request_context(req_id, user_id)

        async def send_wrapper(message):
            # вставим заголовок в самый конец
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                headers.append((b"x-request-id", req_id.encode("utf-8")))
            await send(message)

        # Выполняем запрос
        status = 500
        try:
            await self.app(scope, receive, send_wrapper)
            status = scope.get("_http_status", 200)  # fallback (не обязателен)
        finally:
            duration_ms = int((time.perf_counter() - start) * 1000)

            # 1) Совместимость с существующими тестами (plain):
            request_logger.info(
                f"[X-Request-Id: {req_id}] {request.method} {request.url.path} user: {user_id} "
                f"status: {status} duration_ms: {duration_ms}"
            )

            # 2) Структурированные JSON-логи:
            http_logger.info(
                "http_request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "duration_ms": duration_ms,
                },
            )


async def request_id_middleware(request: Request, call_next: Callable[[Request], Response]):
    # Старый интерфейс для совместимости (если где-то вызывался как классический middleware)
    mw = RequestIdMiddleware(call_next)
    return await mw(request.scope, request.receive, request._send)
