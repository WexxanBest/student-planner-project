from __future__ import annotations

import httpx
import pytest

from app.core.di import get_http_client
from app.main import app


@pytest.mark.asyncio
async def test_preview_weather_uses_overridden_http_client(client: httpx.AsyncClient, auth_token: str) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            status_code=200,
            json={
                "daily": {
                    "time": ["2025-01-01"],
                    "weathercode": [80],
                    "temperature_2m_max": [30],
                    "temperature_2m_min": [-5],
                }
            },
        )

    transport = httpx.MockTransport(handler)
    override_client = httpx.AsyncClient(transport=transport)

    async def _override_http_client():
        return override_client

    app.dependency_overrides[get_http_client] = _override_http_client
    try:
        response = await client.get(
            "/import/preview/weather",
            params={"lat": 55.0, "lon": 37.0, "days": 1},
            headers={"Authorization": f"Bearer {auth_token}"},
        )
    finally:
        app.dependency_overrides.pop(get_http_client, None)
        await override_client.aclose()

    assert response.status_code == 200
    payload = response.json()
    assert payload[0]["title"]
    assert len(calls) == 1

