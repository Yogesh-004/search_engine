from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.ai.embeddings import cosine_similarity
from shared.core.logging import get_logger
from shared.core.metrics import matches_computed
from shared.models import Job, JobEmbedding, UserProfile

logger = get_logger("matching")

SENIORITY_ORDER = {"entry": 1, "mid": 2, "senior": 3, "lead": 4}


@dataclass
class MatchResult:
    job_id: int
    score: float
    missing_skills: list[str] = field(default_factory=list)
    interview_difficulty: float = 0.0
    resume_compatibility: float = 0.0
    priority: str = "low"
    breakdown: dict[str, float] = field(default_factory=dict)


def _seniority_norm(value: str | None) -> int:
    return SENIORITY_ORDER.get((value or "mid").lower(), 2)


def _skills_score(profile_skills: list[str], job_skills: list[str]) -> tuple[float, list[str]]:
    profile = {s.strip().lower() for s in profile_skills if s and s.strip()}
    job = {s.strip().lower() for s in job_skills if s and s.strip()}
    if not job:
        return 1.0, []
    missing = [s for s in job_skills if s.strip().lower() not in profile]
    matched = job & profile
    return len(matched) / len(job), missing


def _filters_score(profile: UserProfile, job: Job) -> float:
    score = 1.0
    if profile.remote_only and not job.remote:
        score *= 0.1
    if profile.visa_needed and not job.visa_sponsorship:
        score *= 0.6
    if (
        not profile.remote_only
        and profile.locations
        and job.location
        and not profile.relocation_ok
        and not job.remote
        and not any(loc.strip().lower() in job.location.lower() for loc in profile.locations)
    ):
        score *= 0.4
    if profile.salary_max and job.salary_min and job.salary_min > profile.salary_max:
        score *= 0.5
    return score


def _seniority_score(profile: UserProfile, job: Job) -> float:
    target = _seniority_norm(profile.desired_seniority)
    job_level = _seniority_norm(
        str(job.ai_metadata.get("seniority", "mid")) if job.ai_metadata else "mid"
    )
    distance = abs(target - job_level)
    return max(0.0, 1.0 - 0.25 * distance)


def compute_match(
    profile: UserProfile, job: Job, job_embedding: list[float] | None = None
) -> MatchResult:
    embedding_sim = 0.5
    if profile.embedding and job_embedding:
        embedding_sim = cosine_similarity(profile.embedding, job_embedding)
    skills, missing = _skills_score(profile.skills, job.skills)
    filters = _filters_score(profile, job)
    seniority = _seniority_score(profile, job)

    score = 0.40 * embedding_sim + 0.25 * skills + 0.20 * filters + 0.15 * seniority
    score = max(0.0, min(1.0, score))

    difficulty = float((job.ai_metadata or {}).get("difficulty", 3) or 3)
    interview_difficulty = min(10.0, difficulty * 2)
    resume_compatibility = round(skills * 100, 1)

    if score >= 0.85:
        priority = "critical"
    elif score >= 0.70:
        priority = "high"
    elif score >= 0.55:
        priority = "medium"
    else:
        priority = "low"

    return MatchResult(
        job_id=job.id,
        score=round(score * 100, 1),
        missing_skills=missing,
        interview_difficulty=round(interview_difficulty, 1),
        resume_compatibility=resume_compatibility,
        priority=priority,
        breakdown={
            "embedding": round(embedding_sim, 4),
            "skills": round(skills, 4),
            "filters": round(filters, 4),
            "seniority": round(seniority, 4),
        },
    )


async def get_job_embedding(session: AsyncSession, job_id: int) -> list[float] | None:
    statement = select(JobEmbedding.vector).where(JobEmbedding.job_id == job_id).limit(1)
    row = (await session.execute(statement)).first()
    return row[0] if row and row[0] else None


async def score_job(session: AsyncSession, profile: UserProfile, job: Job) -> MatchResult:
    embedding = await get_job_embedding(session, job.id)
    matches_computed.inc()
    return compute_match(profile, job, embedding)


async def match_jobs_for_user(
    session: AsyncSession,
    user_id: int,
    limit: int = 50,
    threshold: int = 0,
) -> list[tuple[Job, MatchResult]]:
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        return []

    statement = (
        select(Job)
        .where(Job.is_duplicate.is_(False), Job.posted_at.is_not(None))
        .order_by(Job.posted_at.desc())
        .limit(max(limit * 3, 300))
    )
    jobs = (await session.execute(statement)).scalars().all()

    results: list[tuple[Job, MatchResult]] = []
    for job in jobs:
        match = await score_job(session, profile, job)
        if match.score >= threshold:
            results.append((job, match))
    results.sort(key=lambda item: item[1].score, reverse=True)
    return results[:limit]


async def build_profile_text(profile: UserProfile) -> str:
    return " ".join(
        [
            profile.headline or "",
            profile.summary or "",
            ", ".join(profile.skills or []),
            f"{profile.years_experience} years experience",
            profile.desired_seniority or "",
        ]
    )
