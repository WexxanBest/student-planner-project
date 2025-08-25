from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request

from app.cache.service import cached_get_json
from app.core.utils import user_id_from_request
from app.services.preview_service import preview_news, preview_weather

router = APIRouter()


@router.get("/weather")
async def preview_weather_endpoint(
    request: Request,
    lat: float = Query(..., description="Latitude"),
    lon: float = Query(..., description="Longitude"),
    days: int = Query(3, ge=1, le=7),
    hot_from: float = Query(25.0),
    cold_to: float = Query(0.0),
):
    # Быстрая валидация координат
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise HTTPException(status_code=400, detail="Invalid lat/lon")
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise HTTPException(status_code=400, detail="Invalid lat/lon")

    user_id = user_id_from_request(request)  # 'anon' если без токена

    async def _compute():
        return await preview_weather(lat=lat, lon=lon, days=days, hot_from=hot_from, cold_to=cold_to)

    return await cached_get_json(request, user_id, _compute)


@router.get("/news")
async def preview_news_endpoint(
    request: Request,
    q: str = Query(..., min_length=1),
    from_: Optional[str] = Query(default=None, alias="from"),
    limit: int = Query(20, ge=1, le=50),
):
    user_id = user_id_from_request(request)

    async def _compute():
        return await preview_news(q=q.strip(), from_date=from_, limit=limit)

    return await cached_get_json(request, user_id, _compute)
