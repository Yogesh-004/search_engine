from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from shared.ats.parsers import parse
from shared.connectors.base import RawJob
from shared.core.config import get_settings
from shared.core.db import init_db, ping_db
from shared.core.errors import AppError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.jobs.extractor import detect_skills, normalize
from shared.schemas import ParseRequest

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="job-parsing-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.post("/parsing/extract", tags=["parsing"])
async def extract(body: ParseRequest):
    if body.payload is not None:
        data: Any = body.payload
    elif body.html:
        data = body.html
    else:
        raise AppError("provide either payload or html", 422, "invalid_payload")
    parsed = parse(body.ats_slug, data, body.url)
    return parsed


@app.post("/parsing/normalize", tags=["parsing"])
async def normalize_payload(body: dict[str, Any]):
    raw = RawJob(
        source=body.get("source", "custom"),
        source_id=str(body.get("source_id", "")),
        title=body.get("title", ""),
        company=body.get("company", ""),
        location=body.get("location", ""),
        remote=bool(body.get("remote", False)),
        salary_raw_text=body.get("salary_raw_text", ""),
        salary_min=body.get("salary_min"),
        salary_max=body.get("salary_max"),
        currency=body.get("currency", ""),
        skills=body.get("skills", []),
        department=body.get("department", ""),
        employment_type=body.get("employment_type", ""),
        description=body.get("description", ""),
        apply_url=body.get("apply_url", ""),
        recruiter=body.get("recruiter", ""),
        posted_at=body.get("posted_at"),
        benefits=body.get("benefits", []),
        url=body.get("url", ""),
    )
    normalized = normalize(raw)
    return {
        "posting_id": normalized.posting_id,
        "source": normalized.source,
        "title": normalized.title,
        "company": normalized.company,
        "location": normalized.location,
        "remote": normalized.remote,
        "salary_min": normalized.salary_min,
        "salary_max": normalized.salary_max,
        "currency": normalized.currency,
        "experience_min": normalized.experience_min,
        "experience_max": normalized.experience_max,
        "skills": normalized.skills,
        "department": normalized.department,
        "employment_type": normalized.employment_type,
        "visa_sponsorship": normalized.visa_sponsorship,
        "relocation": normalized.relocation,
        "normalized_hash": normalized.normalized_hash,
    }


@app.post("/parsing/skills", tags=["parsing"])
async def detect(body: dict[str, str]):
    text = body.get("text", "")
    title = body.get("title", "")
    return {"skills": detect_skills(title, text)}


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "job-parsing", "status": "ok"}
