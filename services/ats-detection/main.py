from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.ats.detector import FINGERPRINTS, detect_from_html, detect_from_url, probe
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import AtsType
from shared.schemas import AtsDetectRequest, AtsDetectResponse, AtsTypeOut

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="ats-detection-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.get("/ats/types", response_model=list[AtsTypeOut], tags=["ats"])
async def list_types(session: AsyncSession = Depends(get_session)):
    types = (
        (await session.execute(select(AtsType).where(AtsType.is_active.is_(True)))).scalars().all()
    )
    return [AtsTypeOut.model_validate(t) for t in types]


@app.post("/ats/detect", response_model=AtsDetectResponse, tags=["ats"])
async def detect(body: AtsDetectRequest, session: AsyncSession = Depends(get_session)):
    final_url, ats_slug = await probe(body.url)
    if ats_slug is None:
        ats_slug = detect_from_url(body.url)
    ats = (
        (
            await session.execute(select(AtsType).where(AtsType.slug == ats_slug))
        ).scalar_one_or_none()
        if ats_slug
        else None
    )
    return AtsDetectResponse(
        url=body.url,
        ats_slug=ats_slug,
        ats_name=ats.name if ats else "",
        confidence=1.0 if ats_slug else 0.0,
    )


@app.post("/ats/detect-html", tags=["ats"])
async def detect_html(body: dict):
    html = body.get("html", "")
    slug = detect_from_html(html)
    return {"ats_slug": slug, "confidence": 1.0 if slug else 0.0}


@app.get("/ats/fingerprints", tags=["ats"])
async def fingerprints():
    return FINGERPRINTS


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "ats-detection", "status": "ok"}
