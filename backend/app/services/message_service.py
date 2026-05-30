"""
Message orchestration:

- persist user message + commit
- stream LLM events to client as SSE
- persist assistant message at end (success, error, or stop)

SSE wire format:
    event: reasoning
    data: {"delta": "..."}

    event: content
    data: {"delta": "..."}

    event: done
    data: {"message_id": "...", "usage": {...}, "model": "...", "status": "completed"}

    event: citation
    data: {"index": 1, "chunk_id": "...", ...}

    event: tool_call
    data: {"id": "...", "name": "calculator", "arguments": {...}, "phase": "start"|"result", "result": "..."}

    event: error
    data: {"message": "..."}
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.langfuse_tracing import AssistantTraceRecorder
from app.db import session as db_session
from app.models.conversation import (
    Conversation,
    Message,
    MessageRole,
    MessageStatus,
)
from app.models.user import User
from app.services import attachment_service, conversation_service, model_registry, usage_service
from app.services.agent_service import stream_agent_reply
from app.services.moderation_service import ModerationBlockedError, check_user_text, filter_assistant_text
from app.services.rag_service import inject_rag_context, retrieve_citations

logger = logging.getLogger(__name__)
settings = get_settings()


def _sse(event: str, data: dict) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode()


async def _build_message_history(db: AsyncSession, conv: Conversation) -> list[dict]:
    """Build LLM-ready history.

    - system prompt (if any) goes first
    - skip system messages (already injected)
    - skip assistant messages that ended in error/stopped/empty (don't feed bad context)
    - skip empty content
    """
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at)
    )
    rows = list(result.scalars().all())
    by_msg = await attachment_service.attachments_by_message_ids(db, [m.id for m in rows])
    history: list[dict] = []
    if conv.system_prompt:
        history.append({"role": "system", "content": conv.system_prompt})
    for m in rows:
        if m.role == MessageRole.SYSTEM:
            continue
        if m.role == MessageRole.ASSISTANT and m.status in (
            MessageStatus.ERROR,
            MessageStatus.STOPPED,
        ):
            continue
        text = (m.content or "").strip()
        atts = by_msg.get(m.id, [])
        if m.role == MessageRole.USER and atts:
            content = attachment_service.build_user_llm_content(text, atts, conv.model)
        elif atts:
            ctx = attachment_service.build_attachment_context(atts)
            content = f"{text}\n\n{ctx}".strip() if text else ctx
        else:
            content = text

        if isinstance(content, str):
            if not content:
                continue
        elif isinstance(content, list):
            if not content:
                continue
        else:
            continue

        history.append({"role": m.role.value, "content": content})
    return history


async def _persist_user_message(
    db: AsyncSession, conv: Conversation, content: str, parent_id: str | None
) -> Message:
    msg = Message(
        conversation_id=conv.id,
        parent_id=parent_id,
        role=MessageRole.USER,
        content=content,
        status=MessageStatus.COMPLETED,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


async def _apply_rag(
    db: AsyncSession,
    user: User,
    conv: Conversation,
    query: str,
    history: list[dict],
    knowledge_base_id: str | None,
) -> tuple[list[dict], list[dict]]:
    """Optionally bind KB to conversation, retrieve mock citations, augment history."""
    effective_kb_id = conv.knowledge_base_id
    if knowledge_base_id is not None:
        effective_kb_id = knowledge_base_id or None
        if conv.knowledge_base_id != effective_kb_id:
            conv.knowledge_base_id = effective_kb_id
            await db.commit()
            await db.refresh(conv)

    if not effective_kb_id:
        return history, []

    citations = await retrieve_citations(db, user, effective_kb_id, query)
    return inject_rag_context(history, citations), citations


async def prepare_regenerate(
    db: AsyncSession,
    user: User,
    conv_id: str,
    model: str | None,
    knowledge_base_id: str | None = None,
) -> tuple[Conversation, Message, list[dict], str, list[dict]]:
    """Drop the last assistant message and rebuild history for a fresh attempt.

    Returns the same shape as prepare_send: (conv, user_msg_to_attach_to,
    history, effective_model). `user_msg_to_attach_to` is the user message
    whose response we're regenerating — used as parent_id of the new assistant
    message.
    """
    from fastapi import HTTPException, status

    conv = await conversation_service.get_conversation(db, user, conv_id)
    if model and model != conv.model:
        if not model_registry.is_known_model(model):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown model: {model}",
            )
        conv.model = model
        await db.commit()
        await db.refresh(conv)

    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv_id)
        .order_by(Message.created_at)
    )
    rows = list(result.scalars().all())
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is empty; nothing to regenerate.",
        )

    # Drop trailing assistant messages (could be multiple if user spammed regen).
    last_user: Message | None = None
    while rows and rows[-1].role == MessageRole.ASSISTANT:
        dropped = rows.pop()
        await db.delete(dropped)
    if not rows or rows[-1].role != MessageRole.USER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No prior user message to regenerate from.",
        )
    last_user = rows[-1]
    await db.commit()

    history = await _build_message_history(db, conv)
    effective_model = model or conv.model
    history, citations = await _apply_rag(
        db, user, conv, last_user.content, history, knowledge_base_id
    )
    return conv, last_user, history, effective_model, citations


async def prepare_send(
    db: AsyncSession,
    user: User,
    conv_id: str,
    content: str,
    parent_id: str | None,
    model: str | None,
    knowledge_base_id: str | None = None,
    attachment_ids: list[str] | None = None,
) -> tuple[Conversation, Message, list[dict], str, list[dict]]:
    """Validate ownership, persist user message, build history. Caller will stream."""
    from fastapi import HTTPException, status

    conv = await conversation_service.get_conversation(db, user, conv_id)
    if model and model != conv.model:
        if not model_registry.is_known_model(model):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown model: {model}",
            )
        conv.model = model
        await db.commit()
        await db.refresh(conv)

    attachments: list = []
    if attachment_ids:
        try:
            attachments = await attachment_service.get_owned_ready_attachments(
                db, user, attachment_ids
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc

    try:
        check_user_text(content, source="chat")
    except ModerationBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.detail,
        ) from exc

    user_msg = await _persist_user_message(db, conv, content.strip(), parent_id)
    if attachments:
        await attachment_service.link_attachments_to_message(db, user_msg.id, attachments)

    history = await _build_message_history(db, conv)
    effective_model = model or conv.model
    rag_query = content.strip() or (
        attachment_service.build_attachment_context(attachments) if attachments else ""
    )
    history, citations = await _apply_rag(db, user, conv, rag_query, history, knowledge_base_id)
    return conv, user_msg, history, effective_model, citations


async def messages_to_public(db: AsyncSession, messages: list[Message]) -> list:
    from app.schemas.chat import AttachmentPublic, MessagePublic

    if not messages:
        return []
    by_msg = await attachment_service.attachments_by_message_ids(
        db, [m.id for m in messages]
    )
    out: list[MessagePublic] = []
    for m in messages:
        pub = MessagePublic.model_validate(m)
        atts = by_msg.get(m.id, [])
        pub.attachments = [AttachmentPublic.model_validate(a) for a in atts] if atts else None
        out.append(pub)
    return out


def _merge_tool_call_step(steps: dict[str, dict], payload: dict) -> None:
    tool_id = str(payload.get("id", ""))
    if not tool_id:
        return
    phase = payload.get("phase", "start")
    if phase == "start":
        steps[tool_id] = {
            "id": tool_id,
            "name": payload.get("name", ""),
            "arguments": payload.get("arguments") or {},
            "phase": "start",
        }
        return
    existing = steps.get(tool_id, {"id": tool_id, "name": payload.get("name", ""), "arguments": {}})
    existing.update(
        {
            "name": payload.get("name") or existing.get("name"),
            "arguments": payload.get("arguments") or existing.get("arguments") or {},
            "phase": "result",
            "result": payload.get("result"),
            "error": payload.get("error"),
        }
    )
    steps[tool_id] = existing


async def stream_assistant_reply(
    conv_id: str,
    user_msg_id: str,
    history: list[dict],
    model: str,
    citations: list[dict] | None = None,
    user_id: str | None = None,
) -> AsyncIterator[bytes]:
    """Yield SSE bytes; persists assistant message in a fresh session at end."""
    started_at = time.monotonic()
    reasoning_buf: list[str] = []
    content_buf: list[str] = []
    usage: dict | None = None
    final_status = MessageStatus.COMPLETED
    error_message: str | None = None
    reasoning_started_at: float | None = None
    reasoning_finished_at: float | None = None
    tool_steps: dict[str, dict] = {}

    lf = AssistantTraceRecorder(
        user_id=user_id or "anonymous",
        session_id=conv_id,
        model=model,
        input_messages=history,
        metadata={"user_msg_id": user_msg_id},
    )
    lf.start()

    for citation in citations or []:
        yield _sse("citation", citation)

    try:
        async for ev in stream_agent_reply(history, model):
            lf.record_event(ev)
            t = ev.get("type")
            if t == "tool_call":
                payload = {k: v for k, v in ev.items() if k != "type"}
                _merge_tool_call_step(tool_steps, payload)
                yield _sse("tool_call", payload)
            elif t == "reasoning":
                if reasoning_started_at is None:
                    reasoning_started_at = time.monotonic()
                reasoning_buf.append(ev["delta"])
                yield _sse("reasoning", {"delta": ev["delta"]})
            elif t == "content":
                if reasoning_started_at is not None and reasoning_finished_at is None:
                    reasoning_finished_at = time.monotonic()
                content_buf.append(ev["delta"])
                yield _sse("content", {"delta": ev["delta"]})
            elif t == "usage":
                usage = ev.get("usage")
            elif t == "error":
                final_status = MessageStatus.ERROR
                error_message = ev.get("message", "unknown error")
                yield _sse("error", {"message": error_message})
                break
    except Exception as e:  # noqa: BLE001
        logger.exception("stream_assistant_reply crashed")
        final_status = MessageStatus.ERROR
        error_message = str(e)
        lf.record_event({"type": "error", "message": error_message})
        yield _sse("error", {"message": error_message})

    lf.finish(status=final_status.value)

    # Persist assistant message in a fresh session (request session may be closed)
    elapsed_ms = int((time.monotonic() - started_at) * 1000)
    reasoning_duration_ms: int | None = None
    if reasoning_started_at is not None:
        end = reasoning_finished_at or time.monotonic()
        reasoning_duration_ms = int((end - reasoning_started_at) * 1000)

    async with db_session.AsyncSessionLocal() as db:
        try:
            final_content = filter_assistant_text("".join(content_buf), source="assistant")
            assistant = Message(
                conversation_id=conv_id,
                parent_id=user_msg_id,
                role=MessageRole.ASSISTANT,
                content=final_content,
                reasoning_content="".join(reasoning_buf) or None,
                reasoning_duration_ms=reasoning_duration_ms,
                prompt_tokens=(usage or {}).get("prompt_tokens"),
                completion_tokens=(usage or {}).get("completion_tokens"),
                total_tokens=(usage or {}).get("total_tokens"),
                model=model,
                status=final_status,
                citations=citations or None,
                tool_calls=list(tool_steps.values()) or None,
            )
            db.add(assistant)
            await db.flush()
            await conversation_service.touch_conversation(db, conv_id)
            if final_status == MessageStatus.COMPLETED and usage:
                conv = await db.get(Conversation, conv_id)
                if conv:
                    prompt_t = int(usage.get("prompt_tokens") or 0)
                    completion_t = int(usage.get("completion_tokens") or 0)
                    total_t = int(usage.get("total_tokens") or prompt_t + completion_t)
                    await usage_service.record_usage(
                        db,
                        user_id=conv.user_id,
                        model=model,
                        prompt_tokens=prompt_t,
                        completion_tokens=completion_t,
                        total_tokens=total_t,
                        conversation_id=conv_id,
                        message_id=assistant.id,
                        reasoning_tokens=usage.get("reasoning_tokens"),
                        latency_ms=elapsed_ms,
                    )
            await db.commit()
            await db.refresh(assistant)
            assistant_id = assistant.id
        except Exception as e:  # noqa: BLE001
            logger.exception("failed to persist assistant message")
            await db.rollback()
            assistant_id = ""
            if final_status == MessageStatus.COMPLETED:
                final_status = MessageStatus.ERROR
                error_message = error_message or str(e)

    done_payload = {
        "message_id": assistant_id,
        "model": model,
        "status": final_status.value,
        "usage": usage,
        "reasoning_duration_ms": reasoning_duration_ms,
        "elapsed_ms": elapsed_ms,
    }
    if error_message and final_status == MessageStatus.ERROR:
        done_payload["error"] = error_message
    yield _sse("done", done_payload)
