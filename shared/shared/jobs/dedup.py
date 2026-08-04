from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.jobs.extractor import NormalizedJob
from shared.models import Job, JobSource, JobVersion


async def find_existing(
    session: AsyncSession, normalized: NormalizedJob, source: JobSource | None = None
) -> Job | None:
    by_hash = await session.execute(
        select(Job).where(Job.normalized_hash == normalized.normalized_hash)
    )
    job = by_hash.scalar_one_or_none()
    if job is not None:
        return job
    if source is not None and normalized.posting_id:
        by_posting = await session.execute(
            select(Job).where(Job.source_id == source.id, Job.posting_id == normalized.posting_id)
        )
        return by_posting.scalar_one_or_none()
    return None


async def create_job(
    session: AsyncSession, normalized: NormalizedJob, source: JobSource | None = None
) -> Job:
    job = Job(
        posting_id=normalized.posting_id,
        source_id=source.id if source else None,
        title=normalized.title,
        company_name=normalized.company,
        location=normalized.location,
        remote=normalized.remote,
        salary_min=normalized.salary_min,
        salary_max=normalized.salary_max,
        currency=normalized.currency,
        experience_min=normalized.experience_min,
        experience_max=normalized.experience_max,
        skills=normalized.skills,
        preferred_skills=normalized.preferred_skills,
        department=normalized.department,
        employment_type=normalized.employment_type,
        description=normalized.description,
        apply_url=normalized.apply_url,
        recruiter=normalized.recruiter,
        posted_at=normalized.posted_at,
        benefits=normalized.benefits,
        visa_sponsorship=normalized.visa_sponsorship,
        relocation=normalized.relocation,
        normalized_hash=normalized.normalized_hash,
    )
    session.add(job)
    await session.flush()
    session.add(
        JobVersion(
            job_id=job.id,
            version=1,
            content_hash=normalized.normalized_hash,
            snapshot={
                "title": job.title,
                "company": job.company_name,
                "location": job.location,
                "salary": [job.salary_min, job.salary_max],
                "skills": job.skills,
            },
        )
    )
    return job


async def record_duplicate(session: AsyncSession, job: Job, canonical: Job) -> None:
    job.is_duplicate = True
    job.canonical_job_id = canonical.id
    await session.flush()


async def store_job(
    session: AsyncSession, normalized: NormalizedJob, source: JobSource | None = None
) -> tuple[Job, bool]:
    existing = await find_existing(session, normalized, source)
    if existing is not None:
        return existing, False
    job = await create_job(session, normalized, source)
    return job, True
