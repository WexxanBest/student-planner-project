from __future__ import annotations

import pytest
import respx
from httpx import AsyncClient, Response

from app.services.nager import NAGER_BASE_URL


@pytest.mark.asyncio
@respx.mock
async def test_import_nager_success_and_dedup(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    year, country = 2025, "RO"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    respx.get(url).mock(
        return_value=Response(
            200,
            json=[
                {"date": "2025-12-01", "localName": "Ziua Națională a României", "name": "National Day"},
                {"date": "2025-01-01", "localName": "Anul Nou", "name": "New Year"},
            ],
        )
    )

    r1 = await client.post(f"/import/nager?country={country}&year={year}", headers=headers)
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["imported"] == 2
    assert body1["skipped"] == 0

    # второй импорт — дублей не появляется
    r2 = await client.post(f"/import/nager?country={country}&year={year}", headers=headers)
    assert r2.status_code == 200
    body2 = r2.json()
    assert body2["imported"] == 0
    assert body2["skipped"] == 2


@pytest.mark.asyncio
@respx.mock
async def test_import_nager_external_error(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    year, country = 2025, "RO"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    respx.get(url).mock(return_value=Response(500, json={"error": "oops"}))

    r = await client.post(f"/import/nager?country={country}&year={year}", headers=headers)
    assert r.status_code == 502
    assert r.json()["detail"] == "Nager.Date unavailable"
