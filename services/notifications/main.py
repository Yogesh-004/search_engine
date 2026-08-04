from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import NotFoundError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.matching.engine import score_job
from shared.models import Job, User
from shared.notifications.queue import list_notifications, prepare_notification, stats
from shared.schemas import NotificationOut

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="notification-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.get("/notifications", response_model=list[NotificationOut], tags=["notifications"])
async def notifications(
    user_id: int,
    status: str = "",
    limit: int = Query(default=50, le=200),
    session: AsyncSession = Depends(get_session),
):
    items = await list_notifications(session, user_id, status or None, limit)
    return [NotificationOut.model_validate(n) for n in items]


@app.post("/notifications/prepare", response_model=NotificationOut, tags=["notifications"])
async def prepare(body: dict, session: AsyncSession = Depends(get_session)):
    user_id = body.get("user_id")
    job_id = body.get("job_id")
    if not user_id or not job_id:
        raise NotFoundError("user_id and job_id required")
    user = await session.get(User, user_id)
    job = await session.get(Job, job_id)
    if user is None or job is None:
        raise NotFoundError("user or job not found")

    from shared.models import UserProfile

    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    match = await score_job(session, profile, job) if profile else None
    if match is None:
        raise NotFoundError(f"profile for user {user_id} not found")
    notification = await prepare_notification(session, user, job, match)
    await session.commit()
    return NotificationOut.model_validate(notification)


@app.get("/notifications/stats", tags=["notifications"])
async def notification_stats(session: AsyncSession = Depends(get_session)):
    return await stats(session)


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "notifications", "status": "ok"}
