from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_list_get_update_delete_task(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    # create
    r = await client.post(
        "/tasks",
        json={"title": "Сдать ДЗ по FastAPI", "date": "2025-10-02", "type": "task"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    task = r.json()
    tid = task["id"]

    # get
    r = await client.get(f"/tasks/{tid}", headers=headers)
    assert r.status_code == 200
    assert r.json()["title"] == "Сдать ДЗ по FastAPI"

    # list (filters)
    r = await client.get("/tasks?date=2025-10-02&type=task&q=FastAPI", headers=headers)
    assert r.status_code == 200
    assert len(r.json()) == 1

    # update
    r = await client.patch(f"/tasks/{tid}", json={"status": "done"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["status"] == "done"

    # delete
    r = await client.delete(f"/tasks/{tid}", headers=headers)
    assert r.status_code == 204

    # 404 after delete
    r = await client.get(f"/tasks/{tid}", headers=headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_validation_422(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    r = await client.post("/tasks", json={"title": "", "date": "2025-10-02", "type": "task"}, headers=headers)
    assert r.status_code == 422
