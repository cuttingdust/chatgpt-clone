"""Background ingest tasks."""

from __future__ import annotations

import asyncio
import logging

from app.services.ingest_service import run_document_ingest
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="ingest_document",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
    reject_on_worker_lost=True,
)
def ingest_document_task(self, document_id: str) -> str:
    from app.services.ingest_service import run_document_ingest

    try:
        outcome = asyncio.run(run_document_ingest(document_id))
    except Exception as exc:
        logger.exception("ingest_document_task crashed", extra={"document_id": document_id})
        raise self.retry(exc=exc) from exc

    return outcome.value
