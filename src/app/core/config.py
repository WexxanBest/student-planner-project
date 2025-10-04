from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Optional


def _env_bool(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str) -> Optional[float]:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "" or raw.strip().lower() in {"none", "null"}:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


@dataclass(frozen=True)
class Settings:
    # ==== App ====
    APP_ENV: str = os.getenv("APP_ENV", "dev")
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    TEMPLATES_DIR: Path = BASE_DIR / "templates"

    # ==== Mongo ====
    MONGO_DSN: str = os.getenv("MONGO_DSN", "mongodb://localhost:27017")
    MONGO_DB: str = os.getenv("MONGO_DB", "planner")

    # ==== JWT ====
    JWT_SECRET: str = os.getenv("JWT_SECRET", "change-me-please-32-characters-secret")
    JWT_ALG: str = os.getenv("JWT_ALG", "HS256")
    JWT_EXPIRE_MINUTES: int = _env_int("JWT_EXPIRE_MINUTES", 60)
    PROJECT_DIR: Path = Path(__file__).resolve().parents[2]
    TEMPLATES_DIR: Path = PROJECT_DIR / "src" / "app" / "templates"

    @property
    def access_token_timedelta(self) -> timedelta:
        return timedelta(minutes=self.JWT_EXPIRE_MINUTES)

    # ==== Cache (Redis) ====
    REDIS_URL: str = os.getenv("REDIS_URL", "")
    CACHE_TTL_SECONDS: int = _env_int("CACHE_TTL_SECONDS", 120)
    CACHE_MAX_BYTES: int = _env_int("CACHE_MAX_BYTES", 512 * 1024)

    # ==== Feature flags ====
    DISABLE_MONGO_STARTUP: bool = _env_bool("DISABLE_MONGO_STARTUP")
    DISABLE_REDIS_STARTUP: bool = _env_bool("DISABLE_REDIS_STARTUP")

    # ==== Logging ====
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT: str = os.getenv("LOG_FORMAT", "json")  # json | plain
    LOG_FILE_PATH: str = os.getenv("LOG_FILE_PATH", "logs/app.log")
    LOG_ROTATE_MB: int = _env_int("LOG_ROTATE_MB", 5)
    LOG_BACKUP_COUNT: int = _env_int("LOG_BACKUP_COUNT", 3)

    CACHE_TTL_TASKS: int = _env_int("CACHE_TTL_TASKS", CACHE_TTL_SECONDS)
    CACHE_TTL_PREVIEW: int = _env_int("CACHE_TTL_PREVIEW", 60)

    # ==== Scheduler ====
    SCHED_ENABLE: bool = _env_bool("SCHED_ENABLE")
    SCHED_TIMEZONE: str = os.getenv("SCHED_TIMEZONE", "UTC")
    SCHED_WEATHER_EVERY_HOURS: int = _env_int("SCHED_WEATHER_EVERY_HOURS", 6)
    SCHED_WEATHER_CRON: str = os.getenv("SCHED_WEATHER_CRON", "")
    SCHED_WEATHER_LAT: Optional[float] = _env_float("SCHED_WEATHER_LAT")
    SCHED_WEATHER_LON: Optional[float] = _env_float("SCHED_WEATHER_LON")
    SCHED_WEATHER_DAYS: int = _env_int("SCHED_WEATHER_DAYS", 3)
    SCHED_WEATHER_HOT_FROM: float = _env_float("SCHED_WEATHER_HOT_FROM") or 25.0
    SCHED_WEATHER_COLD_TO: float = _env_float("SCHED_WEATHER_COLD_TO") or 0.0
    SCHED_NEWS_EVERY_MINUTES: int = _env_int("SCHED_NEWS_EVERY_MINUTES", 60)
    SCHED_NEWS_QUERY: str = os.getenv("SCHED_NEWS_QUERY", "")
    SCHED_NEWS_LIMIT: int = _env_int("SCHED_NEWS_LIMIT", 20)
    SCHED_NEWS_FROM: str = os.getenv("SCHED_NEWS_FROM", "")
    SCHED_CLEANUP_CRON: str = os.getenv("SCHED_CLEANUP_CRON", "0 3 * * *")
    REMINDER_LOOKAHEAD_MIN: int = _env_int("REMINDER_LOOKAHEAD_MIN", 15)
    REMINDER_EVERY_SEC: int = _env_int("REMINDER_EVERY_SEC", 60)
    CLEANUP_DONE_OLDER_THAN_DAYS: int = _env_int("CLEANUP_DONE_OLDER_THAN_DAYS", 30)

    # ==== Maintenance ====
    ENABLE_MAINTENANCE_ENDPOINTS: bool = _env_bool("ENABLE_MAINTENANCE_ENDPOINTS")
    MAINTENANCE_TOKEN: str = os.getenv("MAINTENANCE_TOKEN", "")


settings = Settings()

