from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Query
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.celery_app.tasks import interval_for_priority
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import NotFoundError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.models import CareerPage, Company
from shared.schemas import CompanyCreate, CompanyOut

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="company-discovery-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.get("/companies", response_model=list[CompanyOut], tags=["companies"])
async def list_companies(
    industry: str = "",
    source: str = "",
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
):
    statement = select(Company).order_by(Company.priority.asc(), Company.created_at.desc())
    if industry:
        statement = statement.where(Company.industry.ilike(f"%{industry}%"))
    if source:
        statement = statement.where(Company.discovery_source == source)
    statement = statement.limit(limit).offset(offset)
    companies = (await session.execute(statement)).scalars().all()
    return [CompanyOut.model_validate(c) for c in companies]


@app.post("/companies", response_model=CompanyOut, status_code=201, tags=["companies"])
async def create_company(body: CompanyCreate, session: AsyncSession = Depends(get_session)):
    company = Company(
        name=body.name,
        domain=body.domain,
        website=body.website,
        career_url=body.career_url,
        ats_type_id=body.ats_type_id,
        industry=body.industry,
        headquarters_location=body.headquarters_location,
        size_range=body.size_range,
        funding=body.funding,
        priority=body.priority,
        hiring_frequency=body.hiring_frequency,
        discovery_source=body.discovery_source,
        source_urls=body.source_urls,
    )
    session.add(company)
    await session.flush()
    if company.career_url:
        session.add(
            CareerPage(
                company_id=company.id,
                url=company.career_url,
                discovery_source=body.discovery_source,
                check_interval_seconds=interval_for_priority(company.priority),
                last_status="pending",
            )
        )
    await session.commit()
    return CompanyOut.model_validate(company)


@app.get("/companies/{company_id}", response_model=CompanyOut, tags=["companies"])
async def get_company(company_id: int, session: AsyncSession = Depends(get_session)):
    company = await session.get(Company, company_id)
    if company is None:
        raise NotFoundError(f"company {company_id} not found")
    return CompanyOut.model_validate(company)


@app.post("/companies/discover", tags=["companies"])
async def discover(
    sources: str = "yc,crunchbase,github,producthunt",
    limit: int = Query(default=25, le=100),
    session: AsyncSession = Depends(get_session),
):
    from shared.celery_app.tasks import discover_companies as discover_task

    task = discover_task.delay()
    logger.info(
        "company discovery enqueued", extra={"sources": sources, "limit": limit, "task_id": task.id}
    )
    return {"enqueued": True, "task_id": task.id, "sources": sources.split(","), "limit": limit}


@app.get("/companies/{company_id}/career-pages", tags=["companies"])
async def company_pages(company_id: int, session: AsyncSession = Depends(get_session)):
    pages = (
        (await session.execute(select(CareerPage).where(CareerPage.company_id == company_id)))
        .scalars()
        .all()
    )
    return [
        {
            "id": p.id,
            "url": p.url,
            "ats_type_id": p.ats_type_id,
            "check_interval_seconds": p.check_interval_seconds,
            "last_checked_at": p.last_checked_at,
            "last_status": p.last_status,
            "is_enabled": p.is_enabled,
        }
        for p in pages
    ]


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "company-discovery", "status": "ok"}
