from __future__ import annotations

import re
import pytest
import respx
from httpx import AsyncClient, Response

from app.external.weather_open_meteo import OPEN_METEO_BASE_URL


@pytest.mark.asyncio
@respx.mock
async def test_import_weather_rules_and_dedup(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    # Мокаем любой запрос к OPEN_METEO_BASE_URL с query
    respx.get(re.compile(rf"^{re.escape(OPEN_METEO_BASE_URL)}\?.+")).mock(
        return_value=Response(
            200,
            json={
                "daily": {
                    "time": ["2025-10-11", "2025-10-12", "2025-10-13"],
                    "weathercode": [80, 1, 0],  # дождь в первый день
                    "temperature_2m_max": [22, 28, -1],  # жарко во второй
                    "temperature_2m_min": [10, 15, -2],  # холодно в третий
                },
                "daily_units": {},
            },
        )
    )

    body = {"lat": 44.43, "lon": 26.10, "days": 3, "hot_from": 27, "cold_to": 0}
    r1 = await client.post("/import/weather", json=body, headers=headers)
    assert r1.status_code == 200, r1.text
    data1 = r1.json()
    # 3 задачи: зонт, вода, тёплая одежда
    assert data1["imported"] == 3
    assert data1["skipped"] == 0
    assert {d["title"] for d in data1["details"]} == {"Взять зонт", "Пить больше воды", "Тёплая одежда"}

    # повтор — дедуп
    r2 = await client.post("/import/weather", json=body, headers=headers)
    assert r2.status_code == 200
    data2 = r2.json()
    assert data2["imported"] == 0
    assert data2["skipped"] == 3


@pytest.mark.asyncio
@respx.mock
async def test_import_weather_external_error(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    respx.get(re.compile(rf"^{re.escape(OPEN_METEO_BASE_URL)}\?.+")).mock(
        return_value=Response(500, json={"error": "oops"})
    )
    r = await client.post("/import/weather", json={"lat": 44.0, "lon": 26.0}, headers=headers)
    assert r.status_code == 502
    assert r.json()["detail"] == "Open-Meteo unavailable"
