# Backward-compat shim to keep old imports in tests working.
from app.external.nager import (  # noqa: F401
    NAGER_BASE_URL,
    fetch_nager_public_holidays,
    normalize_nager_item,
)
