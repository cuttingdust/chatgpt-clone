"""Knowledge base documents — presigned upload + Celery ingest pipeline."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.knowledge import (
    Chunk,
    Document,
    DocumentStatus,
    KnowledgeBase,
    KnowledgeBaseStatus,
)
from app.models.user import User
from app.schemas.knowledge import (
    DocumentConfirmRequest,
    DocumentDownloadResponse,
    DocumentPresignRequest,
    DocumentPresignResponse,
)
from app.services import knowledge_service, storage_service
from app.services.scan_service import ScanBlockedError, scan_bytes_async
from app.services.ingest_service import run_document_ingest

logger = logging.getLogger(__name__)


async def recompute_kb_stats(db: AsyncSession, kb_id: str) -> None:
    await knowledge_service.recompute_kb_stats(db, kb_id)


async def list_documents(
    db: AsyncSession, user: User, kb_id: str
) -> list[Document]:
    kb = await knowledge_service.get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")
    result = await db.execute(
        select(Document)
        .where(Document.knowledge_base_id == kb_id)
        .order_by(Document.created_at.desc())
    )
    return list(result.scalars().all())


def build_presign(
    kb_id: str, payload: DocumentPresignRequest
) -> DocumentPresignResponse:
    try:
        storage_service.validate_document_upload(
            payload.content_type, payload.size_bytes, payload.filename
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    document_id = str(uuid4())
    object_key = storage_service.document_object_key(
        kb_id, document_id, payload.filename
    )
    storage_service.ensure_bucket()
    upload_url = storage_service.presign_put_url(object_key)
    settings = get_settings()
    return DocumentPresignResponse(
        document_id=document_id,
        object_key=object_key,
        upload_url=upload_url,
        method="PUT",
        expires_in=settings.MINIO_PRESIGN_EXPIRES,
    )


async def confirm_upload(
    db: AsyncSession,
    user: User,
    kb_id: str,
    payload: DocumentConfirmRequest,
) -> Document:
    kb = await knowledge_service.get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")

    expected_prefix = f"knowledge/{kb_id}/"
    if not payload.object_key.startswith(expected_prefix):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="object_key does not belong to this knowledge base",
        )
    if payload.document_id not in payload.object_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="document_id does not match object_key",
        )

    try:
        storage_service.validate_document_upload(
            payload.content_type, payload.size_bytes, payload.filename
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    if not storage_service.object_exists(payload.object_key):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload not found on storage; did the PUT succeed?",
        )

    try:
        raw, _ = storage_service.read_object(payload.object_key)
        await scan_bytes_async(raw, filename=payload.filename, source="document")
    except ScanBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.detail,
        ) from exc

    existing = await db.get(Document, payload.document_id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Document already registered",
        )

    doc = Document(
        id=payload.document_id,
        knowledge_base_id=kb_id,
        filename=payload.filename,
        content_type=payload.content_type,
        size_bytes=payload.size_bytes,
        object_key=payload.object_key,
        chunk_count=0,
        status=DocumentStatus.PROCESSING,
    )
    db.add(doc)
    kb.document_count += 1
    kb.status = KnowledgeBaseStatus.PROCESSING
    kb.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(doc)

    dispatch_document_ingest(doc.id)
    return doc


def _celery_workers_available() -> bool:
    try:
        from app.workers.celery_app import celery_app

        inspect = celery_app.control.inspect(timeout=1.0)
        ping = inspect.ping()
        return bool(ping)
    except Exception:
        return False


def dispatch_document_ingest(document_id: str) -> None:
    """Queue ingest on Celery when a worker is reachable, else run inline."""
    settings = get_settings()
    if settings.INGEST_USE_CELERY and _celery_workers_available():
        try:
            from app.workers.tasks.ingest import ingest_document_task

            ingest_document_task.apply_async(
                args=[document_id],
                task_id=f"ingest-doc-{document_id}",
                queue="ingest",
            )
            return
        except Exception:
            logger.warning(
                "Celery dispatch failed; falling back to inline ingest",
                extra={"document_id": document_id},
            )
    asyncio.create_task(run_document_ingest(document_id))


async def delete_document(
    db: AsyncSession, user: User, kb_id: str, document_id: str
) -> None:
    kb = await knowledge_service.get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")

    doc = await db.get(Document, document_id)
    if not doc or doc.knowledge_base_id != kb_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if doc.object_key:
        storage_service.delete_object(doc.object_key)

    await db.delete(doc)
    await db.flush()
    await recompute_kb_stats(db, kb_id)


async def get_document_download(
    db: AsyncSession, user: User, kb_id: str, document_id: str
) -> DocumentDownloadResponse:
    doc = await _get_owned_document(db, user, kb_id, document_id)
    settings = get_settings()
    ct = doc.content_type.lower()
    viewable = ct == "application/pdf" or ct.startswith("text/")
    return DocumentDownloadResponse(
        download_url=storage_service.presign_get_url(doc.object_key),
        filename=doc.filename,
        content_type=doc.content_type,
        expires_in=settings.MINIO_PRESIGN_EXPIRES,
        viewable=viewable,
    )


async def read_document_content(
    db: AsyncSession, user: User, kb_id: str, document_id: str
) -> tuple[Document, bytes]:
    doc = await _get_owned_document(db, user, kb_id, document_id)
    try:
        data, _ = storage_service.read_object(doc.object_key)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(e),
        ) from e
    return doc, data


async def _get_owned_document(
    db: AsyncSession, user: User, kb_id: str, document_id: str
) -> Document:
    kb = await knowledge_service.get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")

    doc = await db.get(Document, document_id)
    if not doc or doc.knowledge_base_id != kb_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if not doc.object_key or not storage_service.object_exists(doc.object_key):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found in storage",
        )
    return doc


async def list_document_chunks(
    db: AsyncSession, user: User, kb_id: str, document_id: str
) -> list[Chunk]:
    await _get_owned_document(db, user, kb_id, document_id)
    result = await db.execute(
        select(Chunk)
        .where(
            Chunk.document_id == document_id,
            Chunk.knowledge_base_id == kb_id,
        )
        .order_by(Chunk.chunk_index.asc())
    )
    return list(result.scalars().all())


# Backward-compatible alias for tests
simulate_document_ingest = run_document_ingest


# Re-export KB helpers used by routes
list_knowledge_bases = knowledge_service.list_knowledge_bases
get_knowledge_base = knowledge_service.get_knowledge_base
create_knowledge_base = knowledge_service.create_knowledge_base
