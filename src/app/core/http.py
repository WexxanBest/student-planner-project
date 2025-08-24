from __future__ import annotations

from httpx import AsyncClient, Limits


def async_client() -> AsyncClient:
    """Factory for an AsyncClient with sane defaults.

    Use as:
        async with async_client() as client:
            ...
    """
    return AsyncClient(
        timeout=10.0,
        headers={"Accept": "application/json"},
        limits=Limits(max_connections=10, max_keepalive_connections=5),
    )
