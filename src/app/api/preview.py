from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from httpx import AsyncClient

from app.cache.service import cached_get_json
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.di import get_http_client
from app.external.news_spaceflight import fetch_spaceflight_articles, normalize_spaceflight
from app.external.weather_open_meteo import fetch_open_meteo, normalize_open_meteo
from app.repositories import UserDict

router = APIRouter(prefix="/import/preview")


@router.get("/weather")
async def preview_weather(
    request: Request,
    http_client: AsyncClient = Depends(get_http_client),
    lat: float = Query(...),
    lon: float = Query(...),
    days: int = Query(3, ge=1, le=7),
    hot_from: float = Query(25),
    cold_to: float = Query(0),
    user: UserDict = Depends(get_current_user),
):
    async def _compute() -> list[Dict[str, Any]]:
        try:
            raw = await fetch_open_meteo(http_client, lat, lon, days)
        except RuntimeError:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Open-Meteo unavailable")
        items = normalize_open_meteo(raw, lat=lat, lon=lon, hot_from=hot_from, cold_to=cold_to)
        return [
            {
                "title": it["title"],
                "date": it["date"],
                "type": it["type"],
                "source": it.get("source", "open-meteo"),
            }
            for it in items
        ]

    return await cached_get_json(request, user["id"], _compute, ttl=settings.CACHE_TTL_PREVIEW)


@router.get("/news")
async def preview_news(
    request: Request,
    http_client: AsyncClient = Depends(get_http_client),
    q: str = Query(..., min_length=1),
    from_: Optional[str] = Query(None, alias="from"),
    limit: int = Query(20, ge=1, le=50),
    user: UserDict = Depends(get_current_user),
):
    async def _compute() -> list[Dict[str, Any]]:
        try:
            raw = await fetch_spaceflight_articles(http_client, q, from_date=from_, limit=limit)
        except RuntimeError:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Spaceflight News unavailable")
        items = normalize_spaceflight(raw)
        return [
            {
                "title": it["title"],
                "date": it["date"],
                "type": it["type"],
                "source": it.get("source", "spaceflight"),
            }
            for it in items
        ]

    return await cached_get_json(request, user["id"], _compute, ttl=settings.CACHE_TTL_PREVIEW)
