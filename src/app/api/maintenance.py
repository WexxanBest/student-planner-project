from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request, status, FastAPI

from app.cache.service import invalidate_tasks_cache
from app.core.config import settings
from app.core.di import (
    get_http_client_from_app,
    get_tasks_repo_from_app,
    get_users_repo_from_app,
)
from app.external.nager import fetch_nager_public_holidays, normalize_nager_item
from app.scheduler import jobs

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


async def require_admin_token(x_admin_token: str = Header(..., alias="X-Admin-Token")) -> None:
    if not settings.ENABLE_MAINTENANCE_ENDPOINTS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance disabled")
    if not settings.MAINTENANCE_TOKEN:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Maintenance token not configured")
    if x_admin_token != settings.MAINTENANCE_TOKEN:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid maintenance token")


def _normalize_user_ids(raw: Any) -> Optional[List[str]]:
    if raw is None:
        return None
    if isinstance(raw, str):
        raw = [raw]
    if isinstance(raw, list):
        return [str(item) for item in raw if str(item)]
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="user_ids must be string or list")


@router.post("/run-import")
async def run_import(
    request: Request,
    source: str = Query(..., pattern="^(weather|news|nager)$"),
    payload: Optional[Dict[str, Any]] = Body(default=None),
    _: None = Depends(require_admin_token),
):
    body = payload or {}
    if source == "weather":
        summary = await jobs.import_weather(
            request.app,
            lat=body.get("lat"),
            lon=body.get("lon"),
            days=body.get("days"),
            hot_from=body.get("hot_from"),
            cold_to=body.get("cold_to"),
            user_ids=_normalize_user_ids(body.get("user_ids")),
        )
        return {"status": "ok", "imported": summary}
    if source == "news":
        summary = await jobs.import_news(
            request.app,
            query=body.get("query"),
            limit=body.get("limit"),
            from_date=body.get("from"),
            user_ids=_normalize_user_ids(body.get("user_ids")),
        )
        return {"status": "ok", "imported": summary}
    return await _run_nager(request.app, body)


async def _run_nager(app: FastAPI, body: Dict[str, Any]) -> Dict[str, Any]:
    country = str(body.get("country") or "").strip().upper()
    try:
        year = int(body.get("year"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="year is required")
    if not country or len(country) != 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="country is required")
    if year < 1900 or year > 2100:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="year must be 1900..2100")

    user_ids = _normalize_user_ids(body.get("user_ids"))
    http_client = get_http_client_from_app(app)
    tasks_repo = get_tasks_repo_from_app(app)
    users_repo = get_users_repo_from_app(app)
    if user_ids is None:
        users = await users_repo.list_all()
        user_ids = [u["id"] for u in users]
    if not user_ids:
        return {"status": "ok", "imported": {}}

    try:
        raw_items = await fetch_nager_public_holidays(http_client, year, country)
    except RuntimeError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Nager.Date unavailable")
    docs = [normalize_nager_item(it, country) for it in raw_items]

    summary: Dict[str, int] = {}
    for uid in user_ids:
        inserted, _ = await tasks_repo.insert_many_with_source_id(uid, docs)
        summary[uid] = inserted
        if inserted:
            await invalidate_tasks_cache(app, uid)
    return {"status": "ok", "imported": summary}


@router.post("/cleanup")
async def manual_cleanup(
    request: Request,
    payload: Optional[Dict[str, Any]] = Body(default=None),
    _: None = Depends(require_admin_token),
):
    body = payload or {}
    older_than = body.get("older_than_days")
    days: Optional[int]
    if older_than is None:
        days = None
    else:
        try:
            days = int(older_than)
        except (TypeError, ValueError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="older_than_days must be int")
    summary = await jobs.cleanup_done(request.app, older_than_days=days)
    return {"status": "ok", **summary}


@router.post("/check-reminders")
async def manual_reminders(
    request: Request,
    payload: Optional[Dict[str, Any]] = Body(default=None),
    _: None = Depends(require_admin_token),
):
    body = payload or {}
    lookahead = body.get("lookahead_min")
    if lookahead is None:
        minutes = None
    else:
        try:
            minutes = int(lookahead)
        except (TypeError, ValueError):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="lookahead_min must be int")
    summary = await jobs.send_reminders(request.app, lookahead_min=minutes)
    return {"status": "ok", **summary}

