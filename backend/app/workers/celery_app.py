"""Celery application (Phase 3.B.2)."""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "chatgpt_clone",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks.ingest"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.TZ,
    enable_utc=True,
    task_default_queue="celery",
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_ignore_result=True,
    result_expires=3600,
    task_routes={
        "ingest_document": {"queue": "ingest"},
    },
)
