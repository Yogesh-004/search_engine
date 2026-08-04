from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Query
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.ats.detector import detect_from_url, probe
from shared.celery_app.tasks import interval_for_priority, poll_career_page
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import NotFoundError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import AtsType, CareerPage, Company
from shared.schemas import CareerPageCreate, CareerPageOut, CareerPageUpdate

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="career-monitor-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


async def _page_to_out(page: CareerPage, company_name: str, ats_slug: str) -> dict:
    return {
        "id": page.id,
        "company_id": page.company_id,
        "company_name": company_name,
        "url": page.url,
        "ats_type_id": page.ats_type_id,
        "ats_slug": ats_slug,
        "discovery_source": page.discovery_source,
        "check_interval_seconds": page.check_interval_seconds,
        "last_checked_at": page.last_checked_at,
        "last_status": page.last_status,
        "checks_count": page.checks_count,
        "failures_count": page.failures_count,
        "is_enabled": page.is_enabled,
        "priority": (await _page_priority(page)) if False else 0,
        "created_at": page.created_at,
    }


async def _page_priority(page: CareerPage) -> int:
    return page.company.priority if page.company else 3


@app.get("/career-pages", response_model=list[CareerPageOut], tags=["career-monitor"])
async def list_pages(
    status: str = "",
    limit: int = Query(default=100, le=500),
    session: AsyncSession = Depends(get_session),
):
    statement = select(CareerPage).order_by(CareerPage.created_at.desc()).limit(limit)
    if status:
        statement = statement.where(CareerPage.last_status == status)
    pages = (await session.execute(statement)).scalars().all()
    result = []
    for page in pages:
        company = await session.get(Company, page.company_id) if page.company_id else None
        ats = await session.get(AtsType, page.ats_type_id) if page.ats_type_id else None
        out = await _page_to_out(page, company.name if company else "", ats.slug if ats else "")
        out["priority"] = company.priority if company else 3
        result.append(out)
    return result


@app.post("/career-pages", response_model=CareerPageOut, status_code=201, tags=["career-monitor"])
async def create_page(body: CareerPageCreate, session: AsyncSession = Depends(get_session)):
    company = await session.get(Company, body.company_id)
    if company is None:
        raise NotFoundError(f"company {body.company_id} not found")

    ats_type_id = body.ats_type_id
    detected = detect_from_url(body.url)
    if detected and ats_type_id is None:
        ats = (
            await session.execute(select(AtsType).where(AtsType.slug == detected))
        ).scalar_one_or_none()
        ats_type_id = ats.id if ats else None

    interval = body.check_interval_seconds or interval_for_priority(company.priority)
    page = CareerPage(
        company_id=body.company_id,
        url=body.url,
        ats_type_id=ats_type_id,
        discovery_source=body.discovery_source,
        check_interval_seconds=interval,
        is_enabled=body.is_enabled,
        last_status="pending",
    )
    session.add(page)
    company.career_url = company.career_url or body.url
    await session.commit()
    ats = await session.get(AtsType, page.ats_type_id) if page.ats_type_id else None
    out = await _page_to_out(page, company.name, ats.slug if ats else "")
    out["priority"] = company.priority
    return out


@app.patch("/career-pages/{page_id}", response_model=CareerPageOut, tags=["career-monitor"])
async def update_page(
    page_id: int, body: CareerPageUpdate, session: AsyncSession = Depends(get_session)
):
    page = await session.get(CareerPage, page_id)
    if page is None:
        raise NotFoundError(f"career page {page_id} not found")
    updates = body.model_dump(exclude_unset=True)
    priority = updates.pop("priority", None)
    for key, value in updates.items():
        setattr(page, key, value)
    if priority is not None:
        company = await session.get(Company, page.company_id)
        if company is not None:
            company.priority = priority
            page.check_interval_seconds = interval_for_priority(priority)
    await session.commit()
    company = await session.get(Company, page.company_id)
    ats = await session.get(AtsType, page.ats_type_id) if page.ats_type_id else None
    out = await _page_to_out(page, company.name if company else "", ats.slug if ats else "")
    out["priority"] = company.priority if company else 3
    return out


@app.post("/career-pages/{page_id}/check", tags=["career-monitor"])
async def check_page(page_id: int, session: AsyncSession = Depends(get_session)):
    page = await session.get(CareerPage, page_id)
    if page is None:
        raise NotFoundError(f"career page {page_id} not found")
    task = poll_career_page.delay(page_id)
    return {"enqueued": True, "page_id": page_id, "task_id": task.id}


@app.post("/career-pages/detect", tags=["career-monitor"])
async def detect_page(body: dict):
    url = body.get("url", "")
    final_url, ats_slug = await probe(url)
    return {"url": url, "final_url": final_url, "ats_slug": ats_slug}


@app.get("/career-monitor/health", tags=["career-monitor"])
async def monitor_health(session: AsyncSession = Depends(get_session)):
    total = (await session.execute(select(func.count(CareerPage.id)))).scalar_one()
    enabled = (
        await session.execute(
            select(func.count(CareerPage.id)).where(CareerPage.is_enabled.is_(True))
        )
    ).scalar_one()
    failing = (
        await session.execute(
            select(func.count(CareerPage.id)).where(CareerPage.last_status == "failed")
        )
    ).scalar_one()
    now = datetime.now(timezone.utc)
    pages = (
        (await session.execute(select(CareerPage).where(CareerPage.is_enabled.is_(True))))
        .scalars()
        .all()
    )
    due = 0
    for page in pages:
        interval = page.check_interval_seconds or interval_for_priority(3)
        if page.last_checked_at is None or (now - page.last_checked_at).total_seconds() >= interval:
            due += 1
    return {
        "total_pages": total,
        "enabled_pages": enabled,
        "failing_pages": failing,
        "due_now": due,
        "adaptive_intervals_seconds": {
            str(k): v for k, v in {1: 30, 2: 120, 3: 600, 4: 1800}.items()
        },
    }


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "career-monitor", "status": "ok"}
