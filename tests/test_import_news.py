from __future__ import annotations

import re
import pytest
import respx
from httpx import AsyncClient, Response

from app.external.news_spaceflight import SPACEFLIGHT_BASE_URL


@pytest.mark.asyncio
@respx.mock
async def test_import_news_success_and_dedup(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    respx.get(re.compile(rf"^{re.escape(SPACEFLIGHT_BASE_URL)}\?.+")).mock(
        return_value=Response(
            200,
            json={
                "results": [
                    {"id": 101, "title": "SpaceX launches Starlink", "url": "https://x.example/a", "published_at": "2025-10-10T12:00:00Z"},
                    {"id": 202, "title": "Rocket Lab mission", "url": "https://x.example/b", "published_at": "2025-10-11T14:00:00Z"},
                ]
            },
        )
    )

    body = {"q": "spacex", "from": "2025-10-01", "limit": 2}
    r1 = await client.post("/import/news", json=body, headers=headers)
    assert r1.status_code == 200, r1.text
    data1 = r1.json()
    assert data1["imported"] == 2
    assert data1["skipped"] == 0
    assert all(d["type"] == "news" for d in data1["details"])

    r2 = await client.post("/import/news", json=body, headers=headers)
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["imported"] == 0
    assert data2["skipped"] == 2


@pytest.mark.asyncio
@respx.mock
async def test_import_news_external_error(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    respx.get(re.compile(rf"^{re.escape(SPACEFLIGHT_BASE_URL)}\?.+")).mock(
        return_value=Response(500, json={"error": "down"})
    )
    r = await client.post("/import/news", json={"q": "spacex", "limit": 5}, headers=headers)
    assert r.status_code == 502
    assert r.json()["detail"] == "Spaceflight News unavailable"
