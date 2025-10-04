from __future__ import annotations

from httpx import AsyncClient, Limits


def create_http_client() -> AsyncClient:
    return AsyncClient(
        timeout=10.0,
        headers={"Accept": "application/json"},
        limits=Limits(max_connections=10, max_keepalive_connections=5),
    )
