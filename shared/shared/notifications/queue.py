from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.core.logging import get_logger
from shared.core.metrics import notifications_prepared
from shared.matching.engine import MatchResult
from shared.models import Job, Notification, User, UserPreference

logger = get_logger("notifications")

VALID_CHANNELS = ("email", "desktop", "telegram", "discord", "push")


async def prepare_notification(
    session: AsyncSession,
    user: User,
    job: Job,
    match: MatchResult,
    preference: UserPreference | None = None,
) -> Notification:
    if preference is None:
        statement = select(UserPreference).where(UserPreference.user_id == user.id)
        preference = (await session.execute(statement)).scalar_one_or_none()

    channels: list[str] = list(preference.notification_channels) if preference else ["email"]
    channels = [c for c in channels if c in VALID_CHANNELS]
    if not channels:
        channels = ["email"]

    payload: dict[str, object] = {
        "job_id": job.id,
        "title": job.title,
        "company": job.company_name,
        "location": job.location,
        "remote": job.remote,
        "salary": [job.salary_min, job.salary_max],
        "currency": job.currency,
        "apply_url": job.apply_url,
        "match_score": match.score,
        "priority": match.priority,
        "missing_skills": match.missing_skills,
        "summary": job.ai_summary,
    }

    notification = Notification(
        user_id=user.id,
        job_id=job.id,
        match_score=match.score,
        channels=channels,
        type="job_match",
        payload=payload,
        status="prepared",
    )
    session.add(notification)
    await session.flush()
    for channel in channels:
        notifications_prepared.labels(channel=channel).inc()
    logger.info(
        "notification prepared",
        extra={"user_id": user.id, "job_id": job.id, "score": match.score, "channels": channels},
    )
    return notification


async def prepare_for_user(
    session: AsyncSession, user_id: int, job_id: int, match: MatchResult
) -> Notification | None:
    user = await session.get(User, user_id)
    job = await session.get(Job, job_id)
    if user is None or job is None:
        return None
    return await prepare_notification(session, user, job, match)


async def list_notifications(
    session: AsyncSession, user_id: int, status: str | None = None, limit: int = 50
) -> list[Notification]:
    statement = select(Notification).where(Notification.user_id == user_id)
    if status:
        statement = statement.where(Notification.status == status)
    statement = statement.order_by(Notification.created_at.desc()).limit(limit)
    return list((await session.execute(statement)).scalars().all())


async def stats(session: AsyncSession) -> dict[str, int]:
    rows = await session.execute(select(Notification.status, Notification.id))
    counts: dict[str, int] = {"prepared": 0, "queued": 0, "sent": 0}
    for status, _ in rows.all():
        counts[status] = counts.get(status, 0) + 1
    return counts
