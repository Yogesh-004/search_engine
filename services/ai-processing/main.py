from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.ext.asyncio import AsyncSession

from shared.ai.client import LLMClient
from shared.ai.embeddings import get_embedding_provider
from shared.ai.processing import process_job, queue_stats
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import NotFoundError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import Job, JobEmbedding

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="ai-processing-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.get("/ai/queue/stats", tags=["ai"])
async def stats(session: AsyncSession = Depends(get_session)):
    return await queue_stats(session)


@app.post("/ai/process/{job_id}", tags=["ai"])
async def process(job_id: int, session: AsyncSession = Depends(get_session)):
    job = await session.get(Job, job_id)
    if job is None:
        raise NotFoundError(f"job {job_id} not found")
    result = await process_job(session, job_id)
    return result


@app.post("/ai/analyze", tags=["ai"])
async def analyze(body: dict[str, Any]):
    llm = LLMClient(settings)
    from shared.ai.client import build_analysis_prompt, validate_analysis

    system, user = build_analysis_prompt(
        {
            "title": body.get("title", ""),
            "company_name": body.get("company", ""),
            "location": body.get("location", ""),
            "remote": body.get("remote", False),
            "employment_type": body.get("employment_type", ""),
            "skills": body.get("skills", []),
            "description": body.get("description", ""),
        }
    )
    data = await llm.complete_json(system=system, user=user)
    return validate_analysis(data)


@app.get("/ai/embeddings/{job_id}", tags=["ai"])
async def embedding(job_id: int, session: AsyncSession = Depends(get_session)):
    from sqlalchemy import select

    row = (
        await session.execute(select(JobEmbedding).where(JobEmbedding.job_id == job_id).limit(1))
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(f"embedding for job {job_id} not found")
    return {
        "job_id": job_id,
        "model": row.model,
        "dimensions": len(row.vector),
        "vector": row.vector,
    }


@app.post("/ai/embed", tags=["ai"])
async def embed_texts(body: dict[str, Any]):
    texts = body.get("texts", [])
    provider = get_embedding_provider()
    vectors = await provider.embed(texts)
    return {"model": provider.model_name, "vectors": vectors}


@app.get("/ai/model", tags=["ai"])
async def model_info():
    provider = get_embedding_provider()
    return {
        "llm_provider": settings.llm_provider,
        "llm_model": settings.openai_model
        if settings.llm_provider == "openai"
        else settings.llama_model,
        "embedding_provider": provider.provider,
        "embedding_model": provider.model_name,
        "vector_store": settings.qdrant_url,
    }


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "ai-processing", "status": "ok"}
