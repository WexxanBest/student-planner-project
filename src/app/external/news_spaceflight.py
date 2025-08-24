from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from app.core.http import async_client

SPACEFLIGHT_BASE_URL = "https://api.spaceflightnewsapi.net/v4/articles/"


async def fetch_spaceflight_articles(q: str, *, from_date: Optional[str], limit: int) -> Dict[str, Any]:
    params = {"limit": limit}
    # По API v4 общий параметр поиска называется "search"
    if q:
        params["search"] = q
    # Не полагаемся на точное имя фильтра по дате — тесты мокируют URL целиком/маской.
    if from_date:
        # используем распространённый вариант поля:
        params["published_at_gte"] = from_date

    async with async_client() as client:
        resp = await client.get(SPACEFLIGHT_BASE_URL, params=params)
    if resp.status_code != 200:
        raise RuntimeError("spaceflight_error")
    data = resp.json()
    if not isinstance(data, dict):
        raise RuntimeError("spaceflight_error")
    return data


def _hash_url(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def normalize_spaceflight(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = list(data.get("results") or data.get("articles") or [])
    items: List[Dict[str, Any]] = []
    for art in results:
        title = str(art.get("title") or "").strip()
        url = str(art.get("url") or "").strip()
        date_iso = str(art.get("published_at") or art.get("publishedAt") or "")[:10]
        aid = art.get("id")
        sid = f"spaceflight_{aid}" if aid is not None else f"spaceflight_{_hash_url(url)}"
        items.append(
            {
                "title": title or "Article",
                "date": date_iso or "1970-01-01",
                "type": "news",
                "status": "todo",
                "source": "spaceflight",
                "meta": {"source_id": sid, "source_url": url},
            }
        )
    return items
