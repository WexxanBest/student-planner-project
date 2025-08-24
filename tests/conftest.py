from __future__ import annotations

import os
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.db.repositories import InMemoryTasksRepository, InMemoryUsersRepository
from app.db.mongo import get_tasks_repo, get_users_repo


@pytest.fixture(autouse=True, scope="session")
def _env():
    os.environ.setdefault("JWT_SECRET", "test-secret-32-characters-minimum-secret!!!")
    os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
    # выключаем инициализацию Mongo в старте приложения
    os.environ.setdefault("DISABLE_MONGO_STARTUP", "1")
    yield


@pytest.fixture(scope="session", autouse=True)
def override_repos():
    users_repo = InMemoryUsersRepository()
    tasks_repo = InMemoryTasksRepository()

    async def _get_users_repo_override():
        return users_repo

    async def _get_tasks_repo_override():
        return tasks_repo

    app.dependency_overrides[get_users_repo] = _get_users_repo_override
    app.dependency_overrides[get_tasks_repo] = _get_tasks_repo_override
    yield
    app.dependency_overrides.clear()


@pytest.fixture
async def client():
    # На httpx>=0.27 используем ASGITransport без параметра lifespan
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.fixture
async def auth_token(client: AsyncClient) -> str:
    await client.post("/auth/register", json={"email": "alice@example.com", "password": "Qwerty123!"})
    r = await client.post("/auth/login", json={"email": "alice@example.com", "password": "Qwerty123!"})
    return r.json()["access_token"]
