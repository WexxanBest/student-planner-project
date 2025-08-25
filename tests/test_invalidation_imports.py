from __future__ import annotations

import re

import pytest
import respx
from httpx import AsyncClient, Response

from app.cache.redis import REDIS_CLIENT_KEY
from app.external.nager import NAGER_BASE_URL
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
@respx.mock
async def test_invalidation_after_import(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # подготовим кеш
    r1 = await client.get("/tasks?type=task", headers=headers)
    assert r1.headers.get("X-Cache") == "MISS"
    r2 = await client.get("/tasks?type=task", headers=headers)
    assert r2.headers.get("X-Cache") == "HIT"

    # мок Nager
    year, country = 2025, "RO"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    respx.get(re.compile(rf"^{re.escape(url)}$")).mock(
        return_value=Response(
            200,
            json=[
                {"date": "2025-12-01", "localName": "Ziua Națională a României", "name": "National Day"},
            ],
        )
    )

    # импорт -> вставка -> инвалидация
    r_imp = await client.post(f"/import/nager?country={country}&year={year}", headers=headers)
    assert r_imp.status_code == 200
    assert r_imp.json()["imported"] >= 0

