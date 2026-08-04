from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, Query
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import LogRecord
from shared.schemas import LogIngestRequest

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="logging-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.post("/logs/ingest", status_code=202, tags=["logs"])
async def ingest(body: LogIngestRequest, session: AsyncSession = Depends(get_session)):
    record = LogRecord(
        service=body.service or settings.service_name,
        level=body.level,
        message=body.message,
        event=body.event,
    )
    session.add(record)
    await session.commit()
    return {"ingested": True, "id": record.id}


@app.get("/logs/search", tags=["logs"])
async def search(
    service: str = "",
    level: str = "",
    q: str = "",
    limit: int = Query(default=100, le=500),
    session: AsyncSession = Depends(get_session),
):
    statement = select(LogRecord)
    if service:
        statement = statement.where(LogRecord.service == service)
    if level:
        statement = statement.where(LogRecord.level == level.upper())
    if q:
        statement = statement.where(LogRecord.message.ilike(f"%{q}%"))
    statement = statement.order_by(LogRecord.created_at.desc()).limit(limit)
    rows = (await session.execute(statement)).scalars().all()
    return [
        {
            "id": r.id,
            "service": r.service,
            "level": r.level,
            "message": r.message,
            "event": r.event,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@app.get("/logs/stats", tags=["logs"])
async def stats(session: AsyncSession = Depends(get_session)):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    rows = await session.execute(
        select(LogRecord.level, LogRecord.id).where(LogRecord.created_at >= cutoff)
    )
    counts = {}
    for level, _ in rows.all():
        counts[level] = counts.get(level, 0) + 1
    return counts


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "logging", "status": "ok"}
