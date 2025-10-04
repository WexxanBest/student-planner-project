from __future__ import annotations

from typing import Any, Dict, List, Optional

from httpx import AsyncClient

from app.external.news_spaceflight import fetch_spaceflight_articles, normalize_spaceflight
from app.external.weather_open_meteo import fetch_open_meteo, normalize_open_meteo


async def preview_weather(
    client: AsyncClient,
    *,
    lat: float,
    lon: float,
    days: int = 3,
    hot_from: float = 25.0,
    cold_to: float = 0.0,
) -> List[Dict[str, Any]]:
    raw = await fetch_open_meteo(client, lat, lon, days)
    return normalize_open_meteo(raw, lat=lat, lon=lon, hot_from=hot_from, cold_to=cold_to)


async def preview_news(
    client: AsyncClient,
    *,
    q: str,
    from_date: Optional[str],
    limit: int = 20,
) -> List[Dict[str, Any]]:
    raw = await fetch_spaceflight_articles(client, q, from_date=from_date, limit=limit)
    return normalize_spaceflight(raw)
