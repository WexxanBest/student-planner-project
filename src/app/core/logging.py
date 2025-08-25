from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict

from app.core.config import settings
from app.core.utils import get_request_id, get_user_id


class JSONFormatter(logging.Formatter):
    """Простой JSON Lines форматтер с обогащением из contextvars."""

    def format(self, record: logging.LogRecord) -> str:
        base: Dict[str, Any] = {
            "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "message": record.getMessage(),
            "request_id": get_request_id(),
            "user_id": get_user_id(),
        }

        # Дополняем HTTP-полями, если есть
        for key in ("method", "path", "status", "duration_ms"):
            if hasattr(record, key):
                base[key] = getattr(record, key)

        # Ошибки
        if record.exc_info:
            base["error"] = str(record.exc_info[1])
            base["stack"] = self.formatException(record.exc_info)

        return json.dumps(base, ensure_ascii=False)


def _make_stream_handler(fmt: logging.Formatter) -> logging.Handler:
    h = logging.StreamHandler()
    h.setFormatter(fmt)
    return h


def _make_file_handler(fmt: logging.Formatter) -> logging.Handler:
    path = Path(settings.LOG_FILE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    max_bytes = max(1, settings.LOG_ROTATE_MB) * 1024 * 1024
    h = RotatingFileHandler(path, maxBytes=max_bytes, backupCount=settings.LOG_BACKUP_COUNT, encoding="utf-8")
    h.setFormatter(fmt)
    return h


def init_logging() -> None:
    """Инициализирует корневой логгер: stdout + ротация в файл; JSON/Plain из ENV."""
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    fmt = JSONFormatter() if settings.LOG_FORMAT == "json" else logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s"
    )

    root = logging.getLogger()
    # Чистим существующие хендлеры (чтобы не дублировать при переинициализации в тестах)
    for h in list(root.handlers):
        root.removeHandler(h)

    root.setLevel(level)
    root.addHandler(_make_stream_handler(fmt))
    root.addHandler(_make_file_handler(fmt))

    # Немного утихомирим uvicorn/fastapi в тестах
    for noisy in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(level)
