from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from sqlalchemy import select

from shared.celery_app.app import celery_app
from shared.connectors.registry import get_connector
from shared.core.db import get_session_factory
from shared.core.logging import get_logger
from shared.core.metrics import (
    jobs_collected,
    jobs_duplicates,
    jobs_new,
    scrape_duration,
    scrape_runs_total,
)
from shared.jobs.dedup import store_job
from shared.jobs.extractor import normalize
from shared.models import (
    CareerPage,
    Company,
    Job,
    JobSource,
    ProcessingQueue,
    ScrapeRun,
    UserPreference,
    UserProfile,
)

logger = get_logger("celery.tasks")


async def _poll_source_persist(source_id: int) -> dict:
    async with get_session_factory()() as session:
        source = await session.get(JobSource, source_id)
        if source is None or not source.enabled:
            return {"status": "skipped", "source": str(source_id)}
        source.last_status = "running"
        await session.commit()

        run = ScrapeRun(
            source_id=source.id,
            source_slug=source.slug,
            connector=source.connector_type,
            status="running",
        )
        session.add(run)
        await session.commit()
        started = time.perf_counter()

        connector = get_connector(source.slug, source.config)
        found = 0
        errors: list = []
        try:
            raw_jobs = await connector.fetch_jobs()
            for raw in raw_jobs:
                try:
                    normalized = normalize(raw)
                    job, is_new = await store_job(session, normalized, source)
                    if is_new:
                        found += 1
                        session.add(
                            ProcessingQueue(job_id=job.id, stage="analyze", status="pending")
                        )
                    else:
                        jobs_duplicates.labels(source=source.slug).inc()
                except Exception as exc:
                    errors.append({"job": raw.source_id, "error": str(exc)[:500]})
            jobs_collected.labels(source=source.slug).inc(len(raw_jobs))
            jobs_new.labels(source=source.slug).inc(found)
            await session.commit()
        except Exception as exc:
            source.last_status = "failed"
            source.last_error = str(exc)[:2000]
            run.status = "failed"
            run.errors = errors or [{"error": str(exc)[:500]}]
            run.finished_at = datetime.now(timezone.utc)
            await session.commit()
            scrape_runs_total.labels(source=source.slug, status="failed").inc()
            scrape_duration.labels(source=source.slug).observe(time.perf_counter() - started)
            logger.error("connector failed", extra={"source": source.slug, "error": str(exc)})
            return {"status": "failed", "source": source.slug, "error": str(exc)[:500]}
        finally:
            await connector.close()

        source.last_run_at = datetime.now(timezone.utc)
        source.last_status = "success"
        source.jobs_found += found
        run.status = "success"
        run.jobs_found = found
        run.finished_at = datetime.now(timezone.utc)
        await session.commit()
        scrape_runs_total.labels(source=source.slug, status="success").inc()
        scrape_duration.labels(source=source.slug).observe(time.perf_counter() - started)
        return {"status": "success", "source": source.slug, "new_jobs": found}


@celery_app.task(name="shared.celery_app.tasks.poll_source", bind=True, max_retries=3)
def poll_source(self, source_id: int) -> dict:
    logger.info("poll_source received", extra={"source_id": source_id})
    try:
        return asyncio.run(_poll_source_persist(source_id))
    except Exception as exc:
        logger.error("poll_source failed", extra={"source_id": source_id, "error": str(exc)})
        raise self.retry(exc=exc, countdown=30) from exc


def interval_for_priority(priority: int) -> int:
    intervals = {1: 30, 2: 120, 3: 600, 4: 1800}
    return intervals.get(priority, 600)


async def _check_due_dispatch() -> int:
    now = datetime.now(timezone.utc)
    async with get_session_factory()() as session:
        pages = (
            (await session.execute(select(CareerPage).where(CareerPage.is_enabled.is_(True))))
            .scalars()
            .all()
        )
        due: list = []
        for page in pages:
            interval = page.check_interval_seconds or interval_for_priority(3)
            is_due = (
                page.last_checked_at is None
                or (now - page.last_checked_at).total_seconds() >= interval
            )
            if is_due:
                due.append(page)
                page.last_checked_at = now
        await session.commit()
    for page in due:
        poll_career_page.delay(page.id)
    return len(due)


@celery_app.task(name="shared.celery_app.tasks.check_due_career_pages")
def check_due_career_pages() -> int:
    count = asyncio.run(_check_due_dispatch())
    logger.info("checked due career pages", extra={"due": count})
    return count


async def _poll_career_page_persist(page_id: int) -> dict:
    async with get_session_factory()() as session:
        page = await session.get(CareerPage, page_id)
        if page is None or not page.is_enabled:
            return {"status": "skipped", "page_id": page_id}
        company = await session.get(Company, page.company_id)

        from shared.models import AtsType

        ats_slug = None
        if page.ats_type_id:
            ats = await session.get(AtsType, page.ats_type_id)
            ats_slug = ats.slug if ats else None

        api_ats = ("greenhouse", "lever", "ashby", "smartrecruiters", "workday", "zoho")
        slug = ats_slug if ats_slug in api_ats else "html"
        config = {"jobs_url": page.url, "base_url": page.url, "url": page.url}
        if company is not None and company.domain:
            config["company"] = company.domain.split(".")[0]
        connector = get_connector(slug, config)
        started = time.perf_counter()
        try:
            raw_jobs = await connector.fetch_jobs()
            found = 0
            for raw in raw_jobs:
                normalized = normalize(raw)
                job, is_new = await store_job(session, normalized)
                if is_new:
                    found += 1
                    session.add(ProcessingQueue(job_id=job.id, stage="analyze", status="pending"))
            await session.commit()
            page.last_status = "success"
            page.checks_count += 1
            await session.commit()
            scrape_duration.labels(source=ats_slug or "career_page").observe(
                time.perf_counter() - started
            )
            return {"status": "success", "page_id": page_id, "new_jobs": found}
        except Exception as exc:
            page.last_status = "failed"
            page.failures_count += 1
            await session.commit()
            scrape_duration.labels(source=ats_slug or "career_page").observe(
                time.perf_counter() - started
            )
            logger.error("career page poll failed", extra={"page_id": page_id, "error": str(exc)})
            return {"status": "failed", "page_id": page_id, "error": str(exc)[:500]}
        finally:
            await connector.close()


@celery_app.task(name="shared.celery_app.tasks.poll_career_page", bind=True, max_retries=3)
def poll_career_page(self, page_id: int) -> dict:
    try:
        return asyncio.run(_poll_career_page_persist(page_id))
    except Exception as exc:
        logger.error("poll_career_page failed", extra={"page_id": page_id, "error": str(exc)})
        raise self.retry(exc=exc, countdown=30) from exc


@celery_app.task(name="shared.celery_app.tasks.process_job")
def process_job(job_id: int) -> dict:
    from shared.ai.processing import process_job as run_process

    async def _run():
        async with get_session_factory()() as session:
            result = await run_process(session, job_id)
            return {"job_id": result["job_id"], "vector_size": result["vector_size"]}

    return asyncio.run(_run())


@celery_app.task(name="shared.celery_app.tasks.match_and_notify")
def match_and_notify(job_id: int) -> int:
    from shared.matching.engine import score_job
    from shared.notifications.queue import prepare_notification

    async def _match():
        async with get_session_factory()() as session:
            job = await session.get(Job, job_id)
            if job is None:
                return 0
            profiles = (await session.execute(select(UserProfile))).scalars().all()
            prefs = {
                p.user_id: p
                for p in (await session.execute(select(UserPreference))).scalars().all()
            }
            prepared = 0
            for profile in profiles:
                pref = prefs.get(profile.user_id)
                threshold = pref.match_threshold if pref else 60
                match = await score_job(session, profile, job)
                if match.score >= threshold:
                    from shared.models import User

                    user = await session.get(User, profile.user_id)
                    if user is None:
                        continue
                    await prepare_notification(session, user, job, match, pref)
                    prepared += 1
            await session.commit()
            return prepared

    return asyncio.run(_match())


@celery_app.task(name="shared.celery_app.tasks.discover_companies")
def discover_companies() -> int:
    from shared.company.discovery import discover_companies as _discover
    from shared.core.config import get_settings

    async def _run():
        settings = get_settings()
        candidates = await _discover(settings, limit=30)
        async with get_session_factory()() as session:
            seen = {
                name.lower(): None
                for (name,) in (await session.execute(select(Company.name))).all()
            }
            inserted = 0
            for candidate in candidates:
                if candidate.name.lower() in seen:
                    continue
                seen[candidate.name.lower()] = None
                company = Company(
                    name=candidate.name,
                    domain=candidate.domain,
                    website=candidate.website,
                    career_url=candidate.career_url,
                    industry=candidate.industry,
                    headquarters_location=candidate.headquarters_location,
                    size_range=candidate.size_range,
                    funding=candidate.funding or {},
                    priority=candidate.priority,
                    discovery_source=candidate.source,
                )
                session.add(company)
                await session.flush()
                if company.career_url:
                    session.add(
                        CareerPage(
                            company_id=company.id,
                            url=company.career_url,
                            discovery_source=candidate.source,
                            check_interval_seconds=interval_for_priority(company.priority),
                            last_status="pending",
                        )
                    )
                inserted += 1
            await session.commit()
            return inserted

    result = asyncio.run(_run())
    logger.info("company discovery complete", extra={"inserted": result})
    return result
