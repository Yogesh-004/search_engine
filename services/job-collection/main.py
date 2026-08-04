from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, Query
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.celery_app.tasks import poll_source
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import NotFoundError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import Job, JobSource
from shared.schemas import JobOut, JobSourceOut

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="job-collection-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


def _job_out(job: Job, source_slug: str) -> dict:
    data = JobOut.model_validate(job).model_dump()
    data["source_slug"] = source_slug
    return data


@app.get("/jobs", tags=["jobs"])
async def list_jobs(
    q: str = "",
    source: str = "",
    company: str = "",
    remote: bool = False,
    days: int = Query(default=0, ge=0),
    include_duplicates: bool = False,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    sort: str = "newest",
    session: AsyncSession = Depends(get_session),
):
    statement = select(Job)
    if not include_duplicates:
        statement = statement.where(Job.is_duplicate.is_(False))
    if q:
        statement = statement.where(Job.title.ilike(f"%{q}%"))
    if source:
        statement = statement.join(JobSource, Job.source_id == JobSource.id).where(
            JobSource.slug == source
        )
    if company:
        statement = statement.where(Job.company_name.ilike(f"%{company}%"))
    if remote:
        statement = statement.where(Job.remote.is_(True))
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        statement = statement.where(Job.posted_at >= cutoff)
    if sort == "newest":
        statement = statement.order_by(desc(Job.posted_at), desc(Job.id))
    else:
        statement = statement.order_by(asc(Job.title))
    statement = statement.limit(limit).offset(offset)
    jobs = (await session.execute(statement)).scalars().all()

    source_ids = {j.source_id for j in jobs if j.source_id}
    sources = (
        (await session.execute(select(JobSource).where(JobSource.id.in_(source_ids))))
        .scalars()
        .all()
        if source_ids
        else []
    )
    slug_by_id = {s.id: s.slug for s in sources}
    return [_job_out(job, slug_by_id.get(job.source_id, "")) for job in jobs]


@app.get("/jobs/{job_id}", tags=["jobs"])
async def get_job(job_id: int, session: AsyncSession = Depends(get_session)):
    job = await session.get(Job, job_id)
    if job is None:
        raise NotFoundError(f"job {job_id} not found")
    slug = ""
    if job.source_id:
        source = await session.get(JobSource, job.source_id)
        slug = source.slug if source else ""
    return _job_out(job, slug)


@app.get("/jobs/sources", response_model=list[JobSourceOut], tags=["jobs"])
async def list_sources(session: AsyncSession = Depends(get_session)):
    sources = (
        (await session.execute(select(JobSource).order_by(JobSource.priority.asc())))
        .scalars()
        .all()
    )
    return [JobSourceOut.model_validate(s) for s in sources]


@app.post("/jobs/sources/{slug}/sync", tags=["jobs"])
async def sync_source(slug: str, session: AsyncSession = Depends(get_session)):
    source = (
        await session.execute(select(JobSource).where(JobSource.slug == slug))
    ).scalar_one_or_none()
    if source is None:
        raise NotFoundError(f"job source {slug} not found")
    task = poll_source.delay(source.id)
    return {"enqueued": True, "source": slug, "task_id": task.id}


@app.get("/jobs/connectors", tags=["jobs"])
async def list_connectors():
    from shared.connectors.registry import all_connectors

    return all_connectors()


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "job-collection", "status": "ok"}
