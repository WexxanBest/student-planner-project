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
from app.core.config import settings
from app.core.di import init_dependencies, shutdown_dependencies
from app.core.logging import init_logging
from app.middleware.request_id import RequestIdMiddleware
from app.scheduler.setup import shutdown_scheduler, start_scheduler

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

if settings.ENABLE_MAINTENANCE_ENDPOINTS:
    from app.api.maintenance import router as maintenance_router

    app.include_router(maintenance_router)

templates = Jinja2Templates(directory=str(settings.TEMPLATES_DIR))


@app.get("/ui/tasks", response_class=HTMLResponse, tags=["ui"])
async def ui_tasks() -> HTMLResponse:
    html = """<!doctype html><html lang=\"ru\"><head>
      <meta charset=\"utf-8\" />
      <title>Список задач</title>
      <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
      <style>body{font-family:system-ui,Segoe UI,Roboto,Arial,sans-serif;margin:2rem}
      table{border-collapse:collapse} td,th{border:1px solid #ddd;padding:.5rem}</style>
    </head><body>
      <h1>Список задач</h1>
      <p>Используйте DevTools и запрос <code>GET /tasks</code> для чтения API.</p>
    </body></html>"""
    return HTMLResponse(html)


@app.on_event("startup")
async def on_startup() -> None:
    await init_dependencies(app)
    await start_scheduler(app)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    await shutdown_scheduler(app)
    await shutdown_dependencies(app)
