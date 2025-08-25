from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.cache.redis import REDIS_CLIENT_KEY
from fakeredis import aioredis as fakeredis


@pytest.fixture(autouse=True)
async def fake_redis(client: AsyncClient):
    # Достаём FastAPI-приложение из транспорта httpx
    app = getattr(client, "_transport").app  # type: ignore[attr-defined]
    rds = fakeredis.FakeRedis(decode_responses=False)
    setattr(app.state, REDIS_CLIENT_KEY, rds)
    try:
        yield rds
    finally:
        await rds.aclose()


@pytest.mark.asyncio
async def test_invalidation_after_crud(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Создадим запись
    r = await client.post("/tasks", json={"title": "X", "date": "2025-10-01", "type": "task"}, headers=headers)
    assert r.status_code == 201
    tid = r.json()["id"]

    # Заполним кеш списком
    r1 = await client.get("/tasks?type=task", headers=headers)
    assert r1.headers.get("X-Cache") == "MISS"
    r2 = await client.get("/tasks?type=task", headers=headers)
    assert r2.headers.get("X-Cache") == "HIT"

    # Обновление должно инвалидировать кеш
    r_upd = await client.patch(f"/tasks/{tid}", json={"status": "done"}, headers=headers)
    assert r_upd.status_code == 200

    # Следующий список — MISS (свежий)
    r3 = await client.get("/tasks?type=task", headers=headers)
    assert r3.headers.get("X-Cache") == "MISS"

    # И дальше — HIT
    r4 = await client.get("/tasks?type=task", headers=headers)
    assert r4.headers.get("X-Cache") == "HIT"
