from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.core.db import ping_db
from shared.core.redis import ping_redis
from shared.models import (
    CareerPage,
    Company,
    Job,
    JobSource,
    Notification,
    ProcessingQueue,
    ScrapeRun,
)


async def overview(session: AsyncSession) -> dict[str, object]:
    total_jobs = (await session.execute(select(func.count(Job.id)))).scalar_one()
    today_start = datetime.now(timezone.utc) - timedelta(hours=24)
    week_start = datetime.now(timezone.utc) - timedelta(days=7)
    jobs_today = (
        await session.execute(select(func.count(Job.id)).where(Job.created_at >= today_start))
    ).scalar_one()
    jobs_week = (
        await session.execute(select(func.count(Job.id)).where(Job.created_at >= week_start))
    ).scalar_one()
    companies = (await session.execute(select(func.count(Company.id)))).scalar_one()
    active_pages = (
        await session.execute(
            select(func.count(CareerPage.id)).where(CareerPage.is_enabled.is_(True))
        )
    ).scalar_one()
    sources_enabled = (
        await session.execute(select(func.count(JobSource.id)).where(JobSource.enabled.is_(True)))
    ).scalar_one()

    avg_interval = (
        await session.execute(
            select(func.avg(CareerPage.check_interval_seconds)).where(
                CareerPage.is_enabled.is_(True)
            )
        )
    ).scalar()
    avg_interval = round(float(avg_interval), 1) if avg_interval else 0.0

    ok_runs = (
        await session.execute(select(func.count(ScrapeRun.id)).where(ScrapeRun.status == "success"))
    ).scalar_one()
    failed_runs = (
        await session.execute(select(func.count(ScrapeRun.id)).where(ScrapeRun.status == "failed"))
    ).scalar_one()

    queue_rows = await session.execute(
        select(ProcessingQueue.status, func.count(ProcessingQueue.id)).group_by(
            ProcessingQueue.status
        )
    )
    processing_queue = {status: count for status, count in queue_rows.all()}
    for state in ("pending", "processing", "done", "failed"):
        processing_queue.setdefault(state, 0)

    prepared = (
        await session.execute(
            select(func.count(Notification.id)).where(Notification.status == "prepared")
        )
    ).scalar_one()

    db_ok = await ping_db()
    redis_ok = await ping_redis()

    return {
        "total_jobs": total_jobs,
        "jobs_today": jobs_today,
        "jobs_this_week": jobs_week,
        "companies": companies,
        "active_career_pages": active_pages,
        "sources_enabled": sources_enabled,
        "scrape_runs_ok": ok_runs,
        "scrape_runs_failed": failed_runs,
        "avg_check_interval_seconds": avg_interval,
        "processing_queue": processing_queue,
        "notifications_prepared": prepared,
        "system": {"db": "ok" if db_ok else "down", "redis": "ok" if redis_ok else "down"},
    }


async def timeline(session: AsyncSession, days: int = 14) -> list[dict[str, object]]:
    start = datetime.now(timezone.utc) - timedelta(days=days)
    job_sql = (
        select(func.date(Job.created_at), func.count(Job.id))
        .where(Job.created_at >= start)
        .group_by(func.date(Job.created_at))
    )
    company_sql = (
        select(func.date(Company.created_at), func.count(Company.id))
        .where(Company.created_at >= start)
        .group_by(func.date(Company.created_at))
    )
    job_rows = {str(day): count for day, count in (await session.execute(job_sql)).all()}
    company_rows = {str(day): count for day, count in (await session.execute(company_sql)).all()}

    points: list[dict[str, object]] = []
    for offset in range(days + 1):
        day = (start + timedelta(days=offset)).date()
        key = str(day)
        points.append(
            {"date": key, "jobs": job_rows.get(key, 0), "companies": company_rows.get(key, 0)}
        )
    return points


async def top_sources(session: AsyncSession, limit: int = 10) -> list[dict[str, object]]:
    rows = (
        await session.execute(
            select(JobSource.slug, JobSource.name, JobSource.jobs_found, JobSource.last_status)
            .order_by(JobSource.jobs_found.desc())
            .limit(limit)
        )
    ).all()
    return [
        {"slug": slug, "name": name, "jobs_found": found, "last_status": status}
        for slug, name, found, status in rows
    ]


async def failed_scrapers(session: AsyncSession, limit: int = 20) -> list[dict[str, object]]:
    rows = (
        (
            await session.execute(
                select(ScrapeRun)
                .where(ScrapeRun.status == "failed")
                .order_by(ScrapeRun.started_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": run.id,
            "source_slug": run.source_slug,
            "connector": run.connector,
            "started_at": run.started_at,
            "errors": run.errors,
        }
        for run in rows
    ]
