from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, List

import requests

from planner_cli.models import NAGER_BASE_URL


@dataclass
class NagerClientError(Exception):
    """Base error for Nager client."""
    message: str
    code: int  # 1 for network/HTTP, 2 for bad schema/JSON

    def __str__(self) -> str:  # pragma: no cover
        return self.message


def _build_url(year: int, country: str) -> str:
    return f"{NAGER_BASE_URL}/{year}/{country}"


def fetch_public_holidays(year: int, country: str, *, timeout: int = 10) -> List[dict]:
    """Fetch raw holidays list from Nager.Date.

    Raises:
        NagerClientError(code=1): network/HTTP issues (non-200, timeout, connection).
        NagerClientError(code=2): invalid JSON / unexpected schema / empty list.
    """
    url = _build_url(year, country)
    try:
        resp = requests.get(url, timeout=timeout)
    except requests.Timeout as e:  # network/timeout -> code 1
        raise NagerClientError(
            f"ERROR: Request to Nager.Date timed out for {country}/{year}", 1
        ) from e
    except requests.RequestException as e:
        raise NagerClientError(
            f"ERROR: Network error calling Nager.Date for {country}/{year}", 1
        ) from e

    if resp.status_code != 200:
        raise NagerClientError(
            f"ERROR: Nager.Date responded with {resp.status_code} for {country}/{year}", 1
        )

    try:
        data: Any = resp.json()
    except json.JSONDecodeError as e:
        raise NagerClientError("ERROR: Unexpected response schema from Nager.Date", 2) from e

    if not isinstance(data, list):
        raise NagerClientError("ERROR: Unexpected response schema from Nager.Date", 2)

    if len(data) == 0:
        raise NagerClientError(
            f"ERROR: Empty holidays list from Nager.Date for {country}/{year}", 2
        )

    return data
