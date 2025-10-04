from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from httpx import AsyncClient

from app.cache.service import invalidate_tasks_cache
from app.core.deps import get_current_user
from app.core.di import get_http_client, get_tasks_repo
from app.external.nager import fetch_nager_public_holidays, normalize_nager_item
from app.external.news_spaceflight import fetch_spaceflight_articles, normalize_spaceflight
from app.external.weather_open_meteo import fetch_open_meteo, normalize_open_meteo
from app.repositories import TaskDict, TasksRepository, UserDict

router = APIRouter(prefix="/import")


@router.post("/nager")
async def import_nager(
    request: Request,
    background_tasks: BackgroundTasks,
    country: str = Query(min_length=2, max_length=2, description="ISO-2"),
    year: int = Query(ge=1900, le=2100),
    tasks: TasksRepository = Depends(get_tasks_repo),
    http_client: AsyncClient = Depends(get_http_client),
    user: UserDict = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        raw_items = await fetch_nager_public_holidays(http_client, year, country.upper())
    except RuntimeError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Nager.Date unavailable")

    to_insert: List[TaskDict] = [normalize_nager_item(it, country.upper()) for it in raw_items]
    inserted_count, inserted_docs = await tasks.insert_many_with_source_id(user["id"], to_insert)

    if inserted_count > 0:
        background_tasks.add_task(invalidate_tasks_cache, request.app, user["id"])

    return {
        "imported": inserted_count,
        "skipped": len(to_insert) - inserted_count,
        "details": [
            {"id": d["id"], "title": d["title"], "date": d["date"], "type": d["type"]}
            for d in inserted_docs
        ],
        "errors": [],
    }


@router.post("/weather")
async def import_weather(
    request: Request,
    background_tasks: BackgroundTasks,
    body: Dict[str, Any],
    tasks: TasksRepository = Depends(get_tasks_repo),
    http_client: AsyncClient = Depends(get_http_client),
    user: UserDict = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        lat = float(body["lat"])
        lon = float(body["lon"])
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid lat/lon")

    days = int(body.get("days", 3))
    if not (1 <= days <= 7):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="days must be 1..7")

    hot_from = float(body.get("hot_from", 25))
    cold_to = float(body.get("cold_to", 0))

    try:
        raw = await fetch_open_meteo(http_client, lat, lon, days)
    except RuntimeError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Open-Meteo unavailable")

    to_insert: List[TaskDict] = normalize_open_meteo(raw, lat=lat, lon=lon, hot_from=hot_from, cold_to=cold_to)
    inserted_count, inserted_docs = await tasks.insert_many_with_source_id(user["id"], to_insert)

    if inserted_count > 0:
        background_tasks.add_task(invalidate_tasks_cache, request.app, user["id"])

    return {
        "imported": inserted_count,
        "skipped": len(to_insert) - inserted_count,
        "details": [
            {"id": d["id"], "title": d["title"], "date": d["date"], "type": d["type"]}
            for d in inserted_docs
        ],
        "errors": [],
    }


@router.post("/news")
async def import_news(
    request: Request,
    background_tasks: BackgroundTasks,
    body: Dict[str, Any],
    tasks: TasksRepository = Depends(get_tasks_repo),
    http_client: AsyncClient = Depends(get_http_client),
    user: UserDict = Depends(get_current_user),
) -> Dict[str, Any]:
    q = str(body.get("q") or "").strip()
    if not q:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="q is required")

    from_date: Optional[str] = body.get("from")
    limit = int(body.get("limit", 20))
    if not (1 <= limit <= 50):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="limit must be 1..50")

    try:
        raw = await fetch_spaceflight_articles(http_client, q, from_date=from_date, limit=limit)
    except RuntimeError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Spaceflight News unavailable")

    to_insert: List[TaskDict] = normalize_spaceflight(raw)
    inserted_count, inserted_docs = await tasks.insert_many_with_source_id(user["id"], to_insert)

    if inserted_count > 0:
        background_tasks.add_task(invalidate_tasks_cache, request.app, user["id"])

    return {
        "imported": inserted_count,
        "skipped": len(to_insert) - inserted_count,
        "details": [
            {"id": d["id"], "title": d["title"], "date": d["date"], "type": d["type"]}
            for d in inserted_docs
        ],
        "errors": [],
    }
