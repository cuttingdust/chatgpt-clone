from datetime import UTC

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.conversation import Conversation, Message
from app.models.user import User
from app.schemas.chat import ConversationCreate, ConversationUpdate
from app.services import knowledge_service, model_registry

settings = get_settings()


def _validate_model(model_id: str | None) -> None:
    if model_id is None:
        return
    if not model_registry.is_known_model(model_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown model: {model_id}",
        )


async def list_conversations(db: AsyncSession, user: User) -> list[Conversation]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    )
    return list(result.scalars().all())


async def create_conversation(
    db: AsyncSession, user: User, payload: ConversationCreate
) -> Conversation:
    _validate_model(payload.model)
    conv = Conversation(
        user_id=user.id,
        title=payload.title or "新对话",
        model=payload.model or settings.DEFAULT_LLM_MODEL,
        system_prompt=payload.system_prompt,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return conv


async def get_conversation(db: AsyncSession, user: User, conv_id: str) -> Conversation:
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conv_id, Conversation.user_id == user.id
        )
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv


async def update_conversation(
    db: AsyncSession, user: User, conv_id: str, payload: ConversationUpdate
) -> Conversation:
    _validate_model(payload.model)
    conv = await get_conversation(db, user, conv_id)
    updates = payload.model_dump(exclude_unset=True)
    for field in ("title", "model", "system_prompt"):
        if field in updates:
            setattr(conv, field, updates[field])
    if "knowledge_base_id" in updates:
        kb_id = updates["knowledge_base_id"]
        if kb_id:
            await knowledge_service.get_knowledge_base(db, user, kb_id)
        conv.knowledge_base_id = kb_id
    await db.commit()
    await db.refresh(conv)
    return conv


async def delete_conversation(db: AsyncSession, user: User, conv_id: str) -> None:
    conv = await get_conversation(db, user, conv_id)
    await db.delete(conv)
    await db.commit()


async def list_messages(db: AsyncSession, user: User, conv_id: str) -> list[Message]:
    await get_conversation(db, user, conv_id)  # ownership check
    result = await db.execute(
        select(Message).where(Message.conversation_id == conv_id).order_by(Message.created_at)
    )
    return list(result.scalars().all())


async def touch_conversation(db: AsyncSession, conv_id: str) -> None:
    """Bump conversation.updated_at so the sidebar list resorts."""
    from datetime import datetime

    await db.execute(
        update(Conversation)
        .where(Conversation.id == conv_id)
        .values(updated_at=datetime.now(UTC))
    )
