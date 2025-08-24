from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login_success(client: AsyncClient):
    r1 = await client.post("/auth/register", json={"email": "bob@example.com", "password": "Qwerty123!"})
    assert r1.status_code == 201
    assert r1.json()["email"] == "bob@example.com"

    r2 = await client.post("/auth/login", json={"email": "bob@example.com", "password": "Qwerty123!"})
    assert r2.status_code == 200
    assert "access_token" in r2.json()
    assert r2.json()["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_register_conflict(client: AsyncClient):
    await client.post("/auth/register", json={"email": "dup@example.com", "password": "Qwerty123!"})
    r = await client.post("/auth/register", json={"email": "dup@example.com", "password": "Qwerty123!"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient):
    await client.post("/auth/register", json={"email": "eve@example.com", "password": "Qwerty123!"})
    r = await client.post("/auth/login", json={"email": "eve@example.com", "password": "wrongpass!"})
    assert r.status_code == 401
