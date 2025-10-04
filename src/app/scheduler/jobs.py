from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set

from fastapi import FastAPI

from app.cache.service import invalidate_tasks_cache
from app.core.config import settings
from app.core.di import (
    get_http_client_from_app,
    get_tasks_repo_from_app,
    get_users_repo_from_app,
)
from app.external.news_spaceflight import fetch_spaceflight_articles, normalize_spaceflight
from app.external.weather_open_meteo import fetch_open_meteo, normalize_open_meteo


logger = logging.getLogger("app.scheduler")


async def import_weather(
    app: FastAPI,
    *,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    days: Optional[int] = None,
    hot_from: Optional[float] = None,
    cold_to: Optional[float] = None,
    user_ids: Optional[List[str]] = None,
) -> Dict[str, int]:
    http_client = get_http_client_from_app(app)
    tasks_repo = get_tasks_repo_from_app(app)
    users_repo = get_users_repo_from_app(app)

    lat = lat if lat is not None else settings.SCHED_WEATHER_LAT
    lon = lon if lon is not None else settings.SCHED_WEATHER_LON

    if lat is None or lon is None:
        logger.info("weather_import_skipped", extra={"reason": "missing_coordinates"})
        return {}

    days_val = days if days is not None else settings.SCHED_WEATHER_DAYS
    days_val = max(1, min(7, days_val))
    hot_val = hot_from if hot_from is not None else settings.SCHED_WEATHER_HOT_FROM
    cold_val = cold_to if cold_to is not None else settings.SCHED_WEATHER_COLD_TO

    if user_ids is None:
        users = await users_repo.list_all()
        user_ids = [u["id"] for u in users]
    if not user_ids:
        logger.info("weather_import_skipped", extra={"reason": "no_users"})
        return {}

    summary: Dict[str, int] = {}
    for uid in user_ids:
        try:
            raw = await fetch_open_meteo(http_client, lat, lon, days_val)
        except RuntimeError as exc:
            logger.warning("weather_import_failed", extra={"user_id": uid, "error": str(exc)})
            continue
        docs = normalize_open_meteo(raw, lat=lat, lon=lon, hot_from=hot_val, cold_to=cold_val)
        inserted, _ = await tasks_repo.insert_many_with_source_id(uid, docs)
        summary[uid] = inserted
        if inserted:
            await invalidate_tasks_cache(app, uid)
            logger.info(
                "weather_import",
                extra={"user_id": uid, "inserted": inserted, "coords": {"lat": lat, "lon": lon}},
            )
    return summary


async def import_news(
    app: FastAPI,
    *,
    query: Optional[str] = None,
    limit: Optional[int] = None,
    from_date: Optional[str] = None,
    user_ids: Optional[List[str]] = None,
) -> Dict[str, int]:
    http_client = get_http_client_from_app(app)
    tasks_repo = get_tasks_repo_from_app(app)
    users_repo = get_users_repo_from_app(app)

    query_val = (query if query is not None else settings.SCHED_NEWS_QUERY).strip()
    if not query_val:
        logger.info("news_import_skipped", extra={"reason": "missing_query"})
        return {}
    limit_val = max(1, min(50, limit if limit is not None else settings.SCHED_NEWS_LIMIT))
    from_val = from_date if from_date is not None else (settings.SCHED_NEWS_FROM or None)

    if user_ids is None:
        users = await users_repo.list_all()
        user_ids = [u["id"] for u in users]
    if not user_ids:
        logger.info("news_import_skipped", extra={"reason": "no_users"})
        return {}

    summary: Dict[str, int] = {}
    for uid in user_ids:
        try:
            raw = await fetch_spaceflight_articles(http_client, query_val, from_date=from_val, limit=limit_val)
        except RuntimeError as exc:
            logger.warning("news_import_failed", extra={"user_id": uid, "error": str(exc)})
            continue
        docs = normalize_spaceflight(raw)
        inserted, _ = await tasks_repo.insert_many_with_source_id(uid, docs)
        summary[uid] = inserted
        if inserted:
            await invalidate_tasks_cache(app, uid)
            logger.info(
                "news_import",
                extra={"user_id": uid, "inserted": inserted, "query": query_val, "limit": limit_val},
            )
    return summary


async def cleanup_done(
    app: FastAPI,
    *,
    older_than_days: Optional[int] = None,
) -> Dict[str, object]:
    days = older_than_days if older_than_days is not None else settings.CLEANUP_DONE_OLDER_THAN_DAYS
    days = max(0, days)
    threshold = datetime.now(timezone.utc) - timedelta(days=days)
    tasks_repo = get_tasks_repo_from_app(app)
    removed, users = await tasks_repo.cleanup_done(older_than=threshold)
    for uid in users:
        await invalidate_tasks_cache(app, uid)
    logger.info("cleanup_done", extra={"removed": removed, "users": users, "older_than_days": days})
    return {"removed": removed, "users": users, "older_than_days": days}


async def send_reminders(
    app: FastAPI,
    *,
    lookahead_min: Optional[int] = None,
) -> Dict[str, object]:
    lookahead_minutes = lookahead_min if lookahead_min is not None else settings.REMINDER_LOOKAHEAD_MIN
    lookahead_minutes = max(1, lookahead_minutes)
    lookahead = timedelta(minutes=lookahead_minutes)
    tasks_repo = get_tasks_repo_from_app(app)
    now = datetime.now(timezone.utc)
    due_tasks = await tasks_repo.find_due_for_reminder(now=now, lookahead=lookahead)
    touched_users: Set[str] = set()
    processed = 0
    for task in due_tasks:
        user_id = task.get("user_id")
        if not user_id:
            continue
        title = task.get("title", "")
        remind_at = (task.get("meta") or {}).get("remind_at")
        logger.info(
            "task_reminder",
            extra={"user_id": user_id, "task_id": task.get("id"), "title": title, "remind_at": remind_at},
        )
        await tasks_repo.mark_reminded(user_id, task["id"], now)
        touched_users.add(user_id)
        processed += 1
    for uid in touched_users:
        await invalidate_tasks_cache(app, uid)
    logger.info(
        "reminders_summary",
        extra={"count": processed, "users": sorted(touched_users), "lookahead_min": lookahead_minutes},
    )
    return {"count": processed, "users": sorted(touched_users), "lookahead_min": lookahead_minutes}
