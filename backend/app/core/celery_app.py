"""Celery app configured strictly from REDIS_URL environment variable."""

from celery import Celery

from app.core.config import get_settings


def create_celery_app() -> Celery | None:
    settings = get_settings()
    if not settings.redis_url:
        return None
    celery_app = Celery(
        "voltroute_worker",
        broker=settings.redis_url,
        backend=settings.redis_url,
    )
    celery_app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
    )
    return celery_app
