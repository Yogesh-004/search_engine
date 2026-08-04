from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.ai.client import LLMClient, build_analysis_prompt, validate_analysis
from shared.ai.embeddings import EmbeddingProvider, VectorStore
from shared.core.config import Settings, get_settings
from shared.core.logging import get_logger
from shared.core.metrics import processing_completed, processing_failed
from shared.models import Job, JobEmbedding, ProcessingQueue

logger = get_logger("ai.processing")


async def ensure_queue_entry(
    session: AsyncSession, job_id: int, stage: str = "analyze"
) -> ProcessingQueue:
    statement = select(ProcessingQueue).where(
        ProcessingQueue.job_id == job_id, ProcessingQueue.stage == stage
    )
    entry = (await session.execute(statement)).scalar_one_or_none()
    if entry is None:
        entry = ProcessingQueue(job_id=job_id, stage=stage, status="pending")
        session.add(entry)
        await session.flush()
    return entry


async def analyze_job(llm: LLMClient, job: Job) -> dict[str, Any]:
    system, user = build_analysis_prompt(
        {
            "title": job.title,
            "company_name": job.company_name,
            "location": job.location,
            "remote": job.remote,
            "employment_type": job.employment_type,
            "skills": job.skills,
            "description": job.description,
        }
    )
    data = await llm.complete_json(system=system, user=user)
    return validate_analysis(data)


def build_embed_text(job: Job, analysis: dict[str, Any]) -> str:
    parts = [
        job.title,
        job.company_name,
        job.location,
        ", ".join(job.skills),
        " ".join(analysis.get("keywords", [])),
        analysis.get("summary", ""),
    ]
    return " ".join(p for p in parts if p)


def priority_for_difficulty(difficulty: int) -> int:
    if difficulty >= 5:
        return 1
    if difficulty >= 4:
        return 2
    if difficulty >= 2:
        return 3
    return 4


async def process_job(
    session: AsyncSession,
    job_id: int,
    settings: Settings | None = None,
    llm: LLMClient | None = None,
    provider: EmbeddingProvider | None = None,
    vector_store: VectorStore | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    entry = await ensure_queue_entry(session, job_id)
    entry.status = "processing"
    entry.attempts += 1
    await session.commit()

    try:
        job = await session.get(Job, job_id)
        if job is None:
            raise ValueError(f"job {job_id} not found")

        llm = llm or LLMClient(settings)
        provider = provider or EmbeddingProvider(settings)
        vector_store = vector_store or VectorStore(settings)

        analysis = await analyze_job(llm, job)
        vector = await provider.embed_one(build_embed_text(job, analysis))

        session.add(JobEmbedding(job_id=job.id, model=provider.model_name, vector=vector))
        await vector_store.ensure_collection(len(vector))
        await vector_store.upsert_job(
            job.id,
            vector,
            payload={"title": job.title, "company": job.company_name, "location": job.location},
        )

        job.ai_summary = analysis.get("summary", "")
        job.ai_metadata = analysis
        job.skills = list(dict.fromkeys(job.skills + analysis.get("skills_required", [])))
        job.priority = priority_for_difficulty(analysis.get("difficulty", 3))

        entry.status = "done"
        await session.commit()
        processing_completed.inc()
        return {"job_id": job.id, "analysis": analysis, "vector_size": len(vector)}
    except Exception as exc:
        entry.status = "failed"
        entry.last_error = str(exc)[:2000]
        await session.commit()
        processing_failed.inc()
        logger.error("ai processing failed", extra={"job_id": job_id, "error": str(exc)})
        raise


async def queue_stats(session: AsyncSession) -> dict[str, int]:
    rows = await session.execute(
        select(ProcessingQueue.status, ProcessingQueue.id).where(
            ProcessingQueue.status.in_(("pending", "processing", "done", "failed"))
        )
    )
    stats: dict[str, int] = {"pending": 0, "processing": 0, "done": 0, "failed": 0}
    for status, _ in rows.all():
        stats[status] = stats.get(status, 0) + 1
    return stats
