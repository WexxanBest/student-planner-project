from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from starlette.responses import HTMLResponse

from app.api.auth import router as auth_router
from app.api.importers import router as importers_router
from app.api.preview import router as preview_router
from app.api.tasks import router as tasks_router
from app.cache.redis import close_redis, init_redis
from app.core.config import settings
from app.core.logging import init_logging
from app.db.mongo import close_mongo, init_mongo
from app.middleware.request_id import RequestIdMiddleware

# Инициализация логирования как можно раньше
init_logging()

app = FastAPI(title="Student Planner", version="1.0")

# Middleware
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ALLOW_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(tasks_router, prefix="/tasks", tags=["tasks"])
app.include_router(importers_router, tags=["import"])
app.include_router(preview_router, tags=["preview"])

templates = Jinja2Templates(directory=str(settings.TEMPLATES_DIR))


@app.get("/ui/tasks", response_class=HTMLResponse, tags=["ui"])
async def ui_tasks() -> HTMLResponse:
    html = """<!doctype html><html lang="ru"><head>
      <meta charset="utf-8" />
      <title>Мои задачи — Студенческий планировщик</title>
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <style>body{font-family:system-ui,Segoe UI,Roboto,Arial,sans-serif;margin:2rem}
      table{border-collapse:collapse} td,th{border:1px solid #ddd;padding:.5rem}</style>
    </head><body>
      <h1>Мои задачи</h1>
      <p>Откройте DevTools и выполните авторизацию через API, затем <code>GET /tasks</code>.</p>
    </body></html>"""
    return HTMLResponse(html)

@app.on_event("startup")
async def on_startup() -> None:
    if not settings.DISABLE_MONGO_STARTUP:
        await init_mongo(app)
    if not settings.DISABLE_REDIS_STARTUP:
        await init_redis(app)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    if not settings.DISABLE_MONGO_STARTUP:
        await close_mongo(app)
    if not settings.DISABLE_REDIS_STARTUP:
        await close_redis(app)
