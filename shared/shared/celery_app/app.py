from __future__ import annotations

from datetime import timedelta

from celery import Celery

from shared.core.config import get_settings

settings = get_settings()


def create_celery() -> Celery:
    app = Celery(
        "jobintel",
        broker=settings.rabbitmq_url,
        backend=settings.redis_url,
        include=["shared.celery_app.tasks"],
    )
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_default_queue="pipeline",
        task_default_exchange="pipeline",
        task_default_routing_key="pipeline",
        task_acks_late=True,
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
        task_time_limit=600,
        task_soft_time_limit=540,
        beat_schedule={
            "check-due-career-pages": {
                "task": "shared.celery_app.tasks.check_due_career_pages",
                "schedule": 30.0,
            },
            "discover-companies-daily": {
                "task": "shared.celery_app.tasks.discover_companies",
                "schedule": timedelta(hours=6).total_seconds(),
            },
        },
    )
    return app


celery_app: Celery = create_celery()
