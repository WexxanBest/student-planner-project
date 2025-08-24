from __future__ import annotations

from typing import Any, Dict, List, Protocol, TypedDict


class ImportResult(TypedDict):
    imported: int
    skipped: int
    details: list[dict]
    errors: list[str]


class ExternalImporter(Protocol):
    async def fetch_raw(self, **kwargs) -> Dict[str, Any] | List[Dict[str, Any]]: ...
    def normalize(self, raw: Dict[str, Any] | List[Dict[str, Any]], **kwargs) -> List[Dict[str, Any]]: ...
