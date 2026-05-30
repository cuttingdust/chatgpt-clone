"""Document ingest pipeline: parse → chunk → embed (Phase 3.B.2–3.B.3)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum

import redis

from app.core.config import get_settings
from app.models.knowledge import Chunk, Document, DocumentStatus
from app.services import chunk_service, embedding_service, knowledge_service, parse_service, storage_service

logger = logging.getLogger(__name__)

_LOCK_TTL_SECONDS = 900


class IngestOutcome(str, Enum):
    PROCESSED = "processed"
    SKIPPED_NOT_FOUND = "skipped_not_found"
    SKIPPED_NOT_PROCESSING = "skipped_not_processing"
    SKIPPED_LOCKED = "skipped_locked"
    ERROR = "error"


def _lock_key(document_id: str) -> str:
    return f"ingest:lock:{document_id}"


def _try_acquire_ingest_lock(document_id: str) -> bool:
    try:
        settings = get_settings()
        client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        return bool(client.set(_lock_key(document_id), "1", nx=True, ex=_LOCK_TTL_SECONDS))
    except redis.RedisError:
        return True


def _release_ingest_lock(document_id: str) -> None:
    try:
        settings = get_settings()
        client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        client.delete(_lock_key(document_id))
    except redis.RedisError:
        return


async def run_document_ingest(document_id: str) -> IngestOutcome:
    """Parse a document from object storage, chunk, embed, and persist."""
    from app.db.session import AsyncSessionLocal

    if not _try_acquire_ingest_lock(document_id):
        logger.info("ingest skipped: already running or queued", extra={"document_id": document_id})
        return IngestOutcome.SKIPPED_LOCKED

    try:
        async with AsyncSessionLocal() as db:
            doc = await db.get(Document, document_id)
            if not doc:
                logger.info("ingest skipped: document not found", extra={"document_id": document_id})
                return IngestOutcome.SKIPPED_NOT_FOUND
            if doc.status != DocumentStatus.PROCESSING:
                logger.info(
                    "ingest skipped: status=%s",
                    doc.status.value,
                    extra={"document_id": document_id},
                )
                return IngestOutcome.SKIPPED_NOT_PROCESSING

            try:
                raw, _ = storage_service.read_object(doc.object_key)
            except ValueError as e:
                doc.status = DocumentStatus.ERROR
                doc.error_message = str(e)
                doc.updated_at = datetime.now(timezone.utc)
                await knowledge_service.recompute_kb_stats(db, doc.knowledge_base_id)
                await db.commit()
                return IngestOutcome.ERROR

            try:
                segments = parse_service.extract_text_segments(
                    raw, doc.content_type, doc.filename
                )
                texts = [content for content, _ in segments]
                embeddings = embedding_service.embed_texts(texts)

                for idx, ((content, page), embedding) in enumerate(
                    zip(segments, embeddings, strict=False)
                ):
                    db.add(
                        Chunk(
                            document_id=doc.id,
                            knowledge_base_id=doc.knowledge_base_id,
                            chunk_index=idx,
                            content=content,
                            token_count=chunk_service.estimate_token_count(content),
                            page_number=page,
                            embedding=embedding,
                        )
                    )

                doc.chunk_count = len(segments)
                doc.status = DocumentStatus.READY
                doc.error_message = None
                doc.updated_at = datetime.now(timezone.utc)
                await knowledge_service.recompute_kb_stats(db, doc.knowledge_base_id)
                await db.commit()
                logger.info(
                    "ingest completed",
                    extra={"document_id": document_id, "chunks": len(segments)},
                )
                return IngestOutcome.PROCESSED
            except Exception as exc:
                logger.exception("run_document_ingest failed", extra={"document_id": document_id})
                await db.rollback()
                doc = await db.get(Document, document_id)
                if doc:
                    doc.status = DocumentStatus.ERROR
                    doc.error_message = str(exc)[:500]
                    doc.updated_at = datetime.now(timezone.utc)
                    await knowledge_service.recompute_kb_stats(db, doc.knowledge_base_id)
                    await db.commit()
                return IngestOutcome.ERROR
    finally:
        _release_ingest_lock(document_id)


async def simulate_document_ingest(document_id: str) -> None:
    """Backward-compatible alias used by tests and inline fallback."""
    await run_document_ingest(document_id)
