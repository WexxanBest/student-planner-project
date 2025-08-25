from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path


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
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
    PROJECT_DIR: Path = Path(__file__).resolve().parents[2]
    TEMPLATES_DIR: Path = PROJECT_DIR / "src" / "app" / "templates"

    @property
    def access_token_timedelta(self) -> timedelta:
        return timedelta(minutes=self.JWT_EXPIRE_MINUTES)

    # ==== Cache (Redis) ====
    # Пустая строка — кеш выключен; в тестах подменяется fakeredis в app.state.
    REDIS_URL: str = os.getenv("REDIS_URL", "")
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "120"))
    CACHE_MAX_BYTES: int = int(os.getenv("CACHE_MAX_BYTES", str(512 * 1024)))  # 512 KB

    # ==== Feature flags (для тестов/локалки) ====
    DISABLE_MONGO_STARTUP: bool = os.getenv("DISABLE_MONGO_STARTUP", "0") == "1"
    DISABLE_REDIS_STARTUP: bool = os.getenv("DISABLE_REDIS_STARTUP", "0") == "1"

    # ==== Logging ====
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT: str = os.getenv("LOG_FORMAT", "json")  # json | plain
    LOG_FILE_PATH: str = os.getenv("LOG_FILE_PATH", "logs/app.log")
    LOG_ROTATE_MB: int = int(os.getenv("LOG_ROTATE_MB", "5"))
    LOG_BACKUP_COUNT: int = int(os.getenv("LOG_BACKUP_COUNT", "3"))

    # Переопределение TTL по эндпоинтам (опционально)
    CACHE_TTL_TASKS: int = int(os.getenv("CACHE_TTL_TASKS", str(CACHE_TTL_SECONDS)))
    CACHE_TTL_PREVIEW: int = int(os.getenv("CACHE_TTL_PREVIEW", "60"))


settings = Settings()
