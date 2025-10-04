from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, Tuple

import httpx
import pytest

from app.main import app
from app.repositories import InMemoryTasksRepository, InMemoryUsersRepository
from app.scheduler import jobs


@pytest.fixture
async def app_state_overrides():
    prev_tasks = getattr(app.state, "tasks_repo_override", None)
    prev_users = getattr(app.state, "users_repo_override", None)
    prev_http_client = getattr(app.state, "http_client", None)

    tasks_repo = InMemoryTasksRepository()
    users_repo = InMemoryUsersRepository()

    app.state.tasks_repo_override = tasks_repo
    app.state.users_repo_override = users_repo

    try:
        yield tasks_repo, users_repo
    finally:
        app.state.tasks_repo_override = prev_tasks
        app.state.users_repo_override = prev_users
        if getattr(app.state, "http_client", None) is not None:
            await app.state.http_client.aclose()  # type: ignore[attr-defined]
        if prev_http_client is not None:
            app.state.http_client = prev_http_client
        else:
            if hasattr(app.state, "http_client"):
                delattr(app.state, "http_client")


def _attach_mock_http_client(response_json: Dict[str, object]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, json=response_json)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    app.state.http_client = client


@pytest.mark.asyncio
async def test_import_weather_job_inserts_tasks(app_state_overrides) -> None:
    tasks_repo, users_repo = app_state_overrides
    user = await users_repo.create("alice@example.com", "hash")

    _attach_mock_http_client(
        {
            "daily": {
                "time": ["2025-01-01"],
                "weathercode": [80],
                "temperature_2m_max": [30],
                "temperature_2m_min": [-5],
            }
        }
    )

    summary = await jobs.import_weather(app, lat=10.0, lon=20.0, days=1, user_ids=[user["id"]])
    assert summary[user["id"]] == 3
    stored = await tasks_repo.list(user["id"])
    assert len(stored) == 3


@pytest.mark.asyncio
async def test_import_news_job_inserts_tasks(app_state_overrides) -> None:
    tasks_repo, users_repo = app_state_overrides
    user = await users_repo.create("bob@example.com", "hash")

    _attach_mock_http_client(
        {
            "results": [
                {"id": 1, "title": "Launch", "url": "https://example.com/1", "published_at": "2025-01-01T00:00:00Z"},
                {"id": 2, "title": "Docking", "url": "https://example.com/2", "published_at": "2025-01-02T00:00:00Z"},
            ]
        }
    )

    summary = await jobs.import_news(app, query="space", user_ids=[user["id"]])
    assert summary[user["id"]] == 2
    stored = await tasks_repo.list(user["id"])
    assert {item["title"] for item in stored} == {"Launch", "Docking"}


@pytest.mark.asyncio
async def test_cleanup_done_archives_old_tasks(app_state_overrides) -> None:
    tasks_repo, users_repo = app_state_overrides
    user = await users_repo.create("charlie@example.com", "hash")

    task = await tasks_repo.create(
        user["id"],
        {
            "title": "Old task",
            "date": "2024-01-01",
            "type": "task",
            "status": "todo",
        },
    )
    old_ts = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    await tasks_repo.update(
        user["id"],
        task["id"],
        {"status": "done", "meta": {"completed_at": old_ts}},
    )

    summary = await jobs.cleanup_done(app, older_than_days=5)
    assert summary["removed"] == 1


@pytest.mark.asyncio
async def test_send_reminders_marks_tasks(app_state_overrides) -> None:
    tasks_repo, users_repo = app_state_overrides
    user = await users_repo.create("dora@example.com", "hash")

    remind_at = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    await tasks_repo.create(
        user["id"],
        {
            "title": "Meeting",
            "date": datetime.now().date().isoformat(),
            "type": "meeting",
            "meta": {"remind_at": remind_at},
        },
    )

    summary = await jobs.send_reminders(app, lookahead_min=10)
    assert summary["count"] == 1
    stored = await tasks_repo.list(user["id"])
    assert stored[0]["meta"].get("reminded_at") is not None
