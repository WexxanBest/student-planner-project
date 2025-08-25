from __future__ import annotations

import logging
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.utils import user_id_from_request

logger = logging.getLogger("request")


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Генерация/прокидывание X-Request-Id + лог факта запроса."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        request.state.request_id = req_id

        started = time.perf_counter()
        user_id = user_id_from_request(request)

        try:
            response = await call_next(request)
        except Exception:
            # даже при ошибке проставляем заголовок и логируем
            duration_ms = int((time.perf_counter() - started) * 1000)
            logger.exception(
                "[X-Request-Id: %s] %s %s user: %s status: %s duration_ms: %s",
                req_id,
                request.method,
                request.url.path,
                user_id,
                500,
                duration_ms,
            )
            raise

        response.headers["X-Request-Id"] = req_id
        duration_ms = int((time.perf_counter() - started) * 1000)
        logger.info(
            "[%s] [X-Request-Id: %s] %s %s user: %s status: %s duration_ms: %s",
            time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
            req_id,
            request.method,
            request.url.path,
            user_id,
            response.status_code,
            duration_ms,
        )
        return response
