from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.core.config import settings


@pytest.mark.asyncio
async def test_json_logging_written_to_file(client: AsyncClient, auth_token: str):
    # Делаем запрос, чтобы middleware что-то залогировал
    headers = {"Authorization": f"Bearer {auth_token}"}
    r = await client.get("/tasks", headers=headers)
    assert r.status_code in (200, 204, 404, 500)  # просто чтобы запись была

    # Ищем лог-файл
    log_path = Path(settings.LOG_FILE_PATH)
    assert log_path.exists(), f"Log file not found at {log_path}"

    # Читаем последние строки (файл маленький в тестах)
    content = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert content, "log file is empty"

    # Берем последний JSON и проверяем обязательные поля
    obj = json.loads(content[-1])
    for key in ("time", "level", "message", "request_id", "user_id"):
        assert key in obj

