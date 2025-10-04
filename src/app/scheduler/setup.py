from __future__ import annotations

import logging
from typing import Optional

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
except ModuleNotFoundError:  # pragma: no cover
    AsyncIOScheduler = None  # type: ignore[assignment]
    CronTrigger = None  # type: ignore[assignment]
    IntervalTrigger = None  # type: ignore[assignment]
from fastapi import FastAPI
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.scheduler import jobs

logger = logging.getLogger("app.scheduler")

SCHEDULER_KEY = "scheduler_instance"


def _timezone() -> ZoneInfo:
    try:
        return ZoneInfo(settings.SCHED_TIMEZONE)
    except Exception:  # pragma: no cover
        logger.warning("Invalid timezone provided", extra={"timezone": settings.SCHED_TIMEZONE})
        return ZoneInfo("UTC")


def _weather_trigger() -> Optional[object]:
    if AsyncIOScheduler is None:
        return None
    if settings.SCHED_WEATHER_CRON:
        try:
            return CronTrigger.from_crontab(settings.SCHED_WEATHER_CRON, timezone=_timezone())
        except ValueError as exc:
            logger.warning("Invalid weather cron", extra={"error": str(exc)})
            return None
    if settings.SCHED_WEATHER_EVERY_HOURS > 0:
        return IntervalTrigger(hours=settings.SCHED_WEATHER_EVERY_HOURS, timezone=_timezone())
    return None


def _news_trigger() -> Optional[object]:
    if AsyncIOScheduler is None:
        return None
    if settings.SCHED_NEWS_EVERY_MINUTES > 0:
        return IntervalTrigger(minutes=settings.SCHED_NEWS_EVERY_MINUTES, timezone=_timezone())
    return None


def _cleanup_trigger() -> Optional[object]:
    if CronTrigger is None:
        return None
    try:
        return CronTrigger.from_crontab(settings.SCHED_CLEANUP_CRON, timezone=_timezone())
    except ValueError as exc:
        logger.warning("Invalid cleanup cron", extra={"error": str(exc)})
        return None


def _reminder_trigger() -> Optional[object]:
    if IntervalTrigger is None:
        return None
    if settings.REMINDER_EVERY_SEC > 0:
        return IntervalTrigger(seconds=settings.REMINDER_EVERY_SEC, timezone=_timezone())
    return None


def _register_jobs(scheduler: AsyncIOScheduler, app: FastAPI) -> None:
    weather = _weather_trigger()
    if weather:
        scheduler.add_job(jobs.import_weather, trigger=weather, args=[app], id="import_weather", replace_existing=True)
    news = _news_trigger()
    if news:
        scheduler.add_job(jobs.import_news, trigger=news, args=[app], id="import_news", replace_existing=True)
    cleanup = _cleanup_trigger()
    if cleanup:
        scheduler.add_job(jobs.cleanup_done, trigger=cleanup, args=[app], id="cleanup_done", replace_existing=True)
    reminders = _reminder_trigger()
    if reminders:
        scheduler.add_job(jobs.send_reminders, trigger=reminders, args=[app], id="send_reminders", replace_existing=True)


async def start_scheduler(app: FastAPI) -> Optional[object]:
    if AsyncIOScheduler is None:
        logger.warning("APScheduler not installed; background jobs disabled")
        return None
    if not settings.SCHED_ENABLE:
        logger.info("Scheduler disabled via SCHED_ENABLE")
        return None
    scheduler = AsyncIOScheduler(timezone=_timezone())
    _register_jobs(scheduler, app)
    scheduler.start()
    setattr(app.state, SCHEDULER_KEY, scheduler)
    logger.info("Scheduler started", extra={"jobs": [job.id for job in scheduler.get_jobs()]})
    return scheduler

async def shutdown_scheduler(app: FastAPI) -> None:
    scheduler: Optional[AsyncIOScheduler] = getattr(app.state, SCHEDULER_KEY, None)
    if not scheduler:
        return
    scheduler.remove_all_jobs()
    scheduler.shutdown(wait=False)
    setattr(app.state, SCHEDULER_KEY, None)
    logger.info("Scheduler stopped")


