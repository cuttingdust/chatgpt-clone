from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.chat import (
    ConversationCreate,
    ConversationPublic,
    ConversationUpdate,
    MessagePublic,
    RegenerateRequest,
    SendMessageRequest,
)
from app.services import conversation_service, message_service, quota_service

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationPublic])
async def list_my_conversations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await conversation_service.list_conversations(db, user)


@router.post("", response_model=ConversationPublic, status_code=status.HTTP_201_CREATED)
async def create_my_conversation(
    payload: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await conversation_service.create_conversation(db, user, payload)


@router.get("/{conv_id}", response_model=ConversationPublic)
async def get_my_conversation(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await conversation_service.get_conversation(db, user, conv_id)


@router.patch("/{conv_id}", response_model=ConversationPublic)
async def update_my_conversation(
    conv_id: str,
    payload: ConversationUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await conversation_service.update_conversation(db, user, conv_id, payload)


@router.delete("/{conv_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_conversation(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await conversation_service.delete_conversation(db, user, conv_id)


@router.get("/{conv_id}/messages", response_model=list[MessagePublic])
async def list_conversation_messages(
    conv_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    msgs = await conversation_service.list_messages(db, user, conv_id)
    return await message_service.messages_to_public(db, msgs)


@router.post("/{conv_id}/messages")
async def send_message_sse(
    conv_id: str,
    payload: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Send a user message and stream the assistant reply via SSE.

    Wire format:
        event: reasoning   data: {"delta": "..."}
        event: content     data: {"delta": "..."}
        event: done        data: {"message_id": "...", "model": "...", "status": "...", "usage": {...}}
        event: error       data: {"message": "..."}
    """
    await quota_service.enforce_quota(db, user)
    _conv, user_msg, history, model, citations = await message_service.prepare_send(
        db,
        user,
        conv_id,
        payload.content,
        payload.parent_id,
        payload.model,
        payload.knowledge_base_id,
        payload.attachment_ids,
    )

    return StreamingResponse(
        message_service.stream_assistant_reply(
            conv_id=conv_id,
            user_msg_id=user_msg.id,
            history=history,
            model=model,
            citations=citations,
            user_id=str(user.id),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",  # disable nginx proxy buffering
            "Connection": "keep-alive",
        },
    )


@router.post("/{conv_id}/regenerate")
async def regenerate_last_reply(
    conv_id: str,
    payload: RegenerateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Drop the last assistant message and stream a fresh reply for the
    preceding user message. Same SSE wire format as POST /messages.
    """
    await quota_service.enforce_quota(db, user)
    _conv, user_msg, history, model, citations = await message_service.prepare_regenerate(
        db, user, conv_id, payload.model, payload.knowledge_base_id
    )

    return StreamingResponse(
        message_service.stream_assistant_reply(
            conv_id=conv_id,
            user_msg_id=user_msg.id,
            history=history,
            model=model,
            citations=citations,
            user_id=str(user.id),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
