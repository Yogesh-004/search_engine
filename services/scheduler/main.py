from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.celery_app.app import celery_app
from shared.celery_app.tasks import (
    check_due_career_pages,
    interval_for_priority,
    poll_source,
)
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import NotFoundError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import CareerPage, JobSource, ScrapeRun

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="scheduler-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.get("/scheduler/status", tags=["scheduler"])
async def status(session: AsyncSession = Depends(get_session)):
    now = datetime.now(timezone.utc)
    due_count = 0
    pages = (
        (await session.execute(select(CareerPage).where(CareerPage.is_enabled.is_(True))))
        .scalars()
        .all()
    )
    for page in pages:
        interval = page.check_interval_seconds or interval_for_priority(3)
        is_due = (
            page.last_checked_at is None or (now - page.last_checked_at).total_seconds() >= interval
        )
        if is_due:
            due_count += 1
    sources = (
        await session.execute(
            select(JobSource.slug, JobSource.last_status, JobSource.last_run_at).where(
                JobSource.enabled.is_(True)
            )
        )
    ).all()
    return {
        "service": "scheduler",
        "beat_schedule": {
            "check_due_career_pages": "every 30s",
            "discover_companies": "every 6h",
        },
        "adaptive_intervals_seconds": {
            str(k): v for k, v in {1: 30, 2: 120, 3: 600, 4: 1800}.items()
        },
        "enabled_sources": [
            {"slug": s[0], "last_status": s[1], "last_run_at": s[2]} for s in sources
        ],
        "due_career_pages": due_count,
        "active_career_pages": len(pages),
    }


@app.get("/scheduler/runs", tags=["scheduler"])
async def runs(limit: int = 50, session: AsyncSession = Depends(get_session)):
    rows = (
        (
            await session.execute(
                select(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "source_slug": r.source_slug,
            "connector": r.connector,
            "status": r.status,
            "jobs_found": r.jobs_found,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
            "errors": r.errors,
        }
        for r in rows
    ]


@app.post("/scheduler/trigger/source/{source_id}", tags=["scheduler"])
async def trigger_source(source_id: int, session: AsyncSession = Depends(get_session)):
    source = await session.get(JobSource, source_id)
    if source is None:
        raise NotFoundError(f"job source {source_id} not found")
    task = poll_source.delay(source_id)
    return {"enqueued": True, "source": source.slug, "task_id": task.id}


@app.post("/scheduler/trigger/pages", tags=["scheduler"])
async def trigger_pages():
    task = check_due_career_pages.delay()
    return {"enqueued": True, "task_id": task.id}


@app.get("/scheduler/queue", tags=["scheduler"])
async def queue_info():
    inspector = celery_app.control.inspect()
    return {
        "active": inspector.active(),
        "scheduled": inspector.scheduled(),
        "reserved": inspector.reserved(),
    }


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "scheduler", "status": "ok"}
