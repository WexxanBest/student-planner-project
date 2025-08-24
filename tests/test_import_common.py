from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_weather_validation(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    # invalid lat/lon
    r = await client.post("/import/weather", json={"lat": "NaN", "lon": 26.1}, headers=headers)
    assert r.status_code == 502
    # invalid days
    r = await client.post("/import/weather", json={"lat": 44.4, "lon": 26.1, "days": 9}, headers=headers)
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_news_validation(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    r = await client.post("/import/news", json={"q": ""}, headers=headers)
    assert r.status_code == 400
    r = await client.post("/import/news", json={"q": "x", "limit": 0}, headers=headers)
    assert r.status_code == 400
