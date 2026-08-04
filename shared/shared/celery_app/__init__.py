from shared.celery_app import tasks
from shared.celery_app.app import celery_app

__all__ = ["celery_app", "tasks"]
