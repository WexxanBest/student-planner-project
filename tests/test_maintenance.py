from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict

import httpx
import pytest

from app.api import maintenance as maintenance_module
from app.core.config import settings
from app.main import app
from app.repositories import InMemoryTasksRepository, InMemoryUsersRepository


@pytest.fixture
async def maintenance_state():
    prev_enable = settings.ENABLE_MAINTENANCE_ENDPOINTS
    prev_token = settings.MAINTENANCE_TOKEN
    object.__setattr__(settings, "ENABLE_MAINTENANCE_ENDPOINTS", True)
    object.__setattr__(settings, "MAINTENANCE_TOKEN", "maint-secret")

    if not any(getattr(route, "path", None) == "/maintenance/run-import" for route in app.router.routes):
        app.include_router(maintenance_module.router)

    prev_tasks = getattr(app.state, "tasks_repo_override", None)
    prev_users = getattr(app.state, "users_repo_override", None)
    prev_http_client = getattr(app.state, "http_client", None)

    tasks_repo = InMemoryTasksRepository()
    users_repo = InMemoryUsersRepository()

    app.state.tasks_repo_override = tasks_repo
    app.state.users_repo_override = users_repo

    try:
        yield {
            "token": "maint-secret",
            "tasks_repo": tasks_repo,
            "users_repo": users_repo,
        }
    finally:
        app.state.tasks_repo_override = prev_tasks
        app.state.users_repo_override = prev_users
        current_client = getattr(app.state, "http_client", None)
        if current_client is not None:
            try:
                await current_client.aclose()  # type: ignore[attr-defined]
            except RuntimeError:
                pass
        if prev_http_client is not None:
            app.state.http_client = prev_http_client
        elif hasattr(app.state, "http_client"):
            delattr(app.state, "http_client")
        object.__setattr__(settings, "ENABLE_MAINTENANCE_ENDPOINTS", prev_enable)
        object.__setattr__(settings, "MAINTENANCE_TOKEN", prev_token)


def _attach_http_client(response_json: Dict[str, object]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, json=response_json)

    app.state.http_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_maintenance_weather_run(client: httpx.AsyncClient, maintenance_state) -> None:
    token = maintenance_state["token"]
    tasks_repo: InMemoryTasksRepository = maintenance_state["tasks_repo"]
    users_repo: InMemoryUsersRepository = maintenance_state["users_repo"]

    user = await users_repo.create("demo@example.com", "hash")

    _attach_http_client(
        {
            "daily": {
                "time": ["2025-04-01"],
                "weathercode": [80],
                "temperature_2m_max": [30],
                "temperature_2m_min": [-2],
            }
        }
    )

    response = await client.post(
        "/maintenance/run-import",
        params={"source": "weather"},
        json={"lat": 10, "lon": 20, "user_ids": [user["id"]]},
        headers={"X-Admin-Token": token},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["imported"][user["id"]] == 3
    assert len(await tasks_repo.list(user["id"])) == 3


@pytest.mark.asyncio
async def test_maintenance_cleanup(client: httpx.AsyncClient, maintenance_state) -> None:
    token = maintenance_state["token"]
    tasks_repo: InMemoryTasksRepository = maintenance_state["tasks_repo"]
    users_repo: InMemoryUsersRepository = maintenance_state["users_repo"]
    user = await users_repo.create("cleanup@example.com", "hash")
    task = await tasks_repo.create(
        user["id"],
        {
            "title": "done",
            "date": "2024-01-01",
            "type": "task",
            "status": "todo",
        },
    )
    old_ts = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    await tasks_repo.update(user["id"], task["id"], {"status": "done", "meta": {"completed_at": old_ts}})

    response = await client.post(
        "/maintenance/cleanup",
        json={"older_than_days": 10},
        headers={"X-Admin-Token": token},
    )
    assert response.status_code == 200
    assert response.json()["removed"] == 1


@pytest.mark.asyncio
async def test_maintenance_check_reminders(client: httpx.AsyncClient, maintenance_state) -> None:
    token = maintenance_state["token"]
    tasks_repo: InMemoryTasksRepository = maintenance_state["tasks_repo"]
    users_repo: InMemoryUsersRepository = maintenance_state["users_repo"]
    user = await users_repo.create("reminder@example.com", "hash")
    remind_at = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
    await tasks_repo.create(
        user["id"],
        {
            "title": "Ping",
            "date": datetime.now().date().isoformat(),
            "type": "meeting",
            "meta": {"remind_at": remind_at},
        },
    )

    response = await client.post(
        "/maintenance/check-reminders",
        json={"lookahead_min": 5},
        headers={"X-Admin-Token": token},
    )
    assert response.status_code == 200
    assert response.json()["count"] == 1
