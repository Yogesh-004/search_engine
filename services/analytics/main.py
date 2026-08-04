from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.ext.asyncio import AsyncSession

from shared.analytics.service import failed_scrapers, overview, timeline, top_sources
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.schemas import OverviewOut

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="analytics-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.get("/analytics/overview", response_model=OverviewOut, tags=["analytics"])
async def get_overview(session: AsyncSession = Depends(get_session)):
    return await overview(session)


@app.get("/analytics/timeline", tags=["analytics"])
async def get_timeline(
    days: int = Query(default=14, ge=1, le=90), session: AsyncSession = Depends(get_session)
):
    return await timeline(session, days)


@app.get("/analytics/top-sources", tags=["analytics"])
async def get_top_sources(session: AsyncSession = Depends(get_session)):
    return await top_sources(session)


@app.get("/analytics/failed-scrapers", tags=["analytics"])
async def get_failed_scrapers(session: AsyncSession = Depends(get_session)):
    return await failed_scrapers(session)


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "analytics", "status": "ok"}
