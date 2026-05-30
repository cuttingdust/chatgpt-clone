from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import Document, DocumentStatus, KnowledgeBase, KnowledgeBaseStatus
from app.models.user import User
from app.schemas.knowledge import KnowledgeBaseCreate
from app.services import storage_service


async def list_knowledge_bases(db: AsyncSession, user: User) -> list[KnowledgeBase]:
    result = await db.execute(
        select(KnowledgeBase)
        .where(KnowledgeBase.user_id == user.id)
        .order_by(KnowledgeBase.updated_at.desc())
    )
    return list(result.scalars().all())


async def get_knowledge_base(
    db: AsyncSession, user: User, kb_id: str
) -> KnowledgeBase | None:
    result = await db.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.id == kb_id,
            KnowledgeBase.user_id == user.id,
        )
    )
    return result.scalar_one_or_none()


async def create_knowledge_base(
    db: AsyncSession, user: User, payload: KnowledgeBaseCreate
) -> KnowledgeBase:
    kb = KnowledgeBase(
        user_id=user.id,
        name=payload.name.strip(),
        description=payload.description,
        document_count=0,
        chunk_count=0,
        status=KnowledgeBaseStatus.EMPTY,
    )
    db.add(kb)
    await db.commit()
    await db.refresh(kb)
    return kb


async def delete_knowledge_base(db: AsyncSession, user: User, kb_id: str) -> None:
    kb = await get_knowledge_base(db, user, kb_id)
    if not kb:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found")

    result = await db.execute(
        select(Document).where(Document.knowledge_base_id == kb_id)
    )
    docs = list(result.scalars().all())
    for doc in docs:
        if doc.object_key:
            storage_service.delete_object(doc.object_key)
        await db.delete(doc)

    await db.delete(kb)
    await db.flush()


async def recompute_kb_stats(db: AsyncSession, kb_id: str) -> None:
    """Refresh denormalized counts/status on a knowledge base from its documents."""
    kb = await db.get(KnowledgeBase, kb_id)
    if not kb:
        return

    total_docs = await db.scalar(
        select(func.count(Document.id)).where(Document.knowledge_base_id == kb_id)
    )
    total_chunks = await db.scalar(
        select(func.coalesce(func.sum(Document.chunk_count), 0)).where(
            Document.knowledge_base_id == kb_id,
            Document.status == DocumentStatus.READY,
        )
    )
    processing = await db.scalar(
        select(func.count(Document.id)).where(
            Document.knowledge_base_id == kb_id,
            Document.status == DocumentStatus.PROCESSING,
        )
    )

    kb.document_count = int(total_docs or 0)
    kb.chunk_count = int(total_chunks or 0)
    if kb.document_count == 0:
        kb.status = KnowledgeBaseStatus.EMPTY
    elif int(processing or 0) > 0:
        kb.status = KnowledgeBaseStatus.PROCESSING
    else:
        kb.status = KnowledgeBaseStatus.READY
    kb.updated_at = datetime.now(timezone.utc)
