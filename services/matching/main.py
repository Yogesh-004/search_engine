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
from shared.matching.engine import match_jobs_for_user, score_job
from shared.models import Job, JobSource, UserProfile
from shared.schemas import JobOut, MatchResultOut

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="matching-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


def _job_out(job: Job, source_slug: str) -> dict:
    data = JobOut.model_validate(job).model_dump()
    data["source_slug"] = source_slug
    return data


async def _source_slug(session: AsyncSession, job: Job) -> str:
    if job.source_id:
        source = await session.get(JobSource, job.source_id)
        return source.slug if source else ""
    return ""


@app.get("/matching/jobs", response_model=list[MatchResultOut], tags=["matching"])
async def matched_jobs(
    user_id: int,
    threshold: int = Query(default=0, ge=0, le=100),
    limit: int = Query(default=50, le=100),
    session: AsyncSession = Depends(get_session),
):
    results = await match_jobs_for_user(session, user_id, limit=limit, threshold=threshold)
    output = []
    for job, match in results:
        slug = await _source_slug(session, job)
        output.append(
            MatchResultOut(
                job=JobOut.model_validate(job).model_copy(update={"source_slug": slug}),
                score=match.score,
                missing_skills=match.missing_skills,
                interview_difficulty=match.interview_difficulty,
                resume_compatibility=match.resume_compatibility,
                priority=match.priority,
                breakdown=match.breakdown,
            )
        )
    return output


@app.get("/matching/jobs/{job_id}", response_model=MatchResultOut, tags=["matching"])
async def score_for_job(
    job_id: int,
    user_id: int,
    session: AsyncSession = Depends(get_session),
):
    job = await session.get(Job, job_id)
    if job is None:
        raise NotFoundError(f"job {job_id} not found")
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        raise NotFoundError(f"profile for user {user_id} not found")
    match = await score_job(session, profile, job)
    slug = await _source_slug(session, job)
    return MatchResultOut(
        job=JobOut.model_validate(job).model_copy(update={"source_slug": slug}),
        score=match.score,
        missing_skills=match.missing_skills,
        interview_difficulty=match.interview_difficulty,
        resume_compatibility=match.resume_compatibility,
        priority=match.priority,
        breakdown=match.breakdown,
    )


@app.get("/matching/profile/{user_id}/embedding", tags=["matching"])
async def profile_embedding(user_id: int, session: AsyncSession = Depends(get_session)):
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        raise NotFoundError(f"profile for user {user_id} not found")
    return {
        "user_id": user_id,
        "has_embedding": bool(profile.embedding),
        "dimensions": len(profile.embedding) if profile.embedding else 0,
    }


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "matching", "status": "ok"}
