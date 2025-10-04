from __future__ import annotations

from httpx import AsyncClient

OPEN_METEO_BASE_URL = "https://api.open-meteo.com/v1/forecast"


def _fmt_coord(x: float) -> str:
    return f"{x:.2f}"


def _is_precipitation(code: int) -> bool:
    return (51 <= code <= 57) or (66 <= code <= 67) or (80 <= code <= 82)


async def fetch_open_meteo(client: AsyncClient, lat: float, lon: float, days: int) -> dict[str, object]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "weathercode,temperature_2m_max,temperature_2m_min",
        "forecast_days": days,
        "timezone": "UTC",
    }
    resp = await client.get(OPEN_METEO_BASE_URL, params=params)
    if resp.status_code != 200:
        raise RuntimeError("openmeteo_error")
    data = resp.json()
    if not isinstance(data, dict) or "daily" not in data:
        raise RuntimeError("openmeteo_error")
    return data


def normalize_open_meteo(
    raw: dict[str, object],
    *,
    lat: float,
    lon: float,
    hot_from: float = 25.0,
    cold_to: float = 0.0,
) -> list[dict[str, object]]:
    daily = raw.get("daily") or {}
    dates: list[str] = list(daily.get("time") or [])  # type: ignore[assignment]
    weathercodes: list[int] = list(daily.get("weathercode") or [])  # type: ignore[assignment]
    tmax: list[float] = list(daily.get("temperature_2m_max") or [])  # type: ignore[assignment]
    tmin: list[float] = list(daily.get("temperature_2m_min") or [])  # type: ignore[assignment]

    items: list[dict[str, object]] = []
    lat_s, lon_s = _fmt_coord(lat), _fmt_coord(lon)

    for i, d in enumerate(dates):
        wc = int(weathercodes[i]) if i < len(weathercodes) else 0
        mx = float(tmax[i]) if i < len(tmax) else 0.0
        mn = float(tmin[i]) if i < len(tmin) else 0.0

        # Rule: precipitation => umbrella
        if _is_precipitation(wc):
            items.append(
                {
                    "title": "Взять зонт",
                    "date": d,
                    "type": "task",
                    "status": "todo",
                    "source": "open-meteo",
                    "meta": {"source_id": f"openmeteo_{lat_s}_{lon_s}_{d}_rain"},
                }
            )

        # Rule: hot day
        if mx >= hot_from:
            items.append(
                {
                    "title": "Пить больше воды",
                    "date": d,
                    "type": "task",
                    "status": "todo",
                    "source": "open-meteo",
                    "meta": {"source_id": f"openmeteo_{lat_s}_{lon_s}_{d}_hot"},
                }
            )

        # Rule: cold night/day
        if mn <= cold_to:
            items.append(
                {
                    "title": "Тёплая одежда",
                    "date": d,
                    "type": "task",
                    "status": "todo",
                    "source": "open-meteo",
                    "meta": {"source_id": f"openmeteo_{lat_s}_{lon_s}_{d}_cold"},
                }
            )

    return items
