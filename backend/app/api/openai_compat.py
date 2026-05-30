"""OpenAI-compatible chat completions for external API key callers (Phase 4.B.3)."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_api_key_user
from app.db import session as db_session
from app.db.session import get_db
from app.models.user import User
from app.services import model_registry, quota_service, usage_service
from app.services.moderation_service import ModerationBlockedError, check_user_messages
from app.services.llm_service import stream_chat

router = APIRouter(tags=["openai-compat"])


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatCompletionRequest(BaseModel):
    model: str
    messages: list[ChatMessage] = Field(min_length=1)
    stream: bool = False


def _completion_id() -> str:
    return f"chatcmpl-{uuid.uuid4().hex[:24]}"


def _resolve_model(model: str) -> str:
    if model_registry.is_known_model(model):
        return model
    default = model_registry.default_model_id()
    if model_registry.is_known_model(default):
        return default
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown model: {model}")


async def _run_chat(
    messages: list[dict[str, str]],
    model: str,
) -> tuple[str, dict | None]:
    content_parts: list[str] = []
    usage: dict | None = None
    async for ev in stream_chat(messages, model):
        t = ev.get("type")
        if t == "content":
            content_parts.append(ev["delta"])
        elif t == "usage":
            usage = ev.get("usage")
        elif t == "error":
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=ev.get("message", "LLM error"),
            )
    return "".join(content_parts), usage


def _usage_dict(usage: dict | None) -> dict[str, int]:
    prompt = int((usage or {}).get("prompt_tokens") or 0)
    completion = int((usage or {}).get("completion_tokens") or 0)
    total = int((usage or {}).get("total_tokens") or prompt + completion)
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
    }


async def _record_usage(
    db: AsyncSession | None,
    user: User,
    model: str,
    usage: dict | None,
) -> None:
    if not usage:
        return
    u = _usage_dict(usage)

    async def _write(session: AsyncSession) -> None:
        await usage_service.record_usage(
            session,
            user_id=user.id,
            model=model,
            prompt_tokens=u["prompt_tokens"],
            completion_tokens=u["completion_tokens"],
            total_tokens=u["total_tokens"],
        )
        await session.commit()

    if db is not None:
        await _write(db)
    else:
        async with db_session.AsyncSessionLocal() as session:
            await _write(session)


async def _stream_openai_chunks(
    *,
    completion_id: str,
    model: str,
    messages: list[dict[str, str]],
    user: User,
) -> AsyncIterator[bytes]:
    created = int(time.time())
    content_parts: list[str] = []
    usage: dict | None = None

    async for ev in stream_chat(messages, model):
        t = ev.get("type")
        if t == "content":
            delta = ev["delta"]
            content_parts.append(delta)
            chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": delta},
                        "finish_reason": None,
                    }
                ],
            }
            yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode()
        elif t == "usage":
            usage = ev.get("usage")
        elif t == "error":
            err = {"error": {"message": ev.get("message", "LLM error"), "type": "server_error"}}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n".encode()
            yield b"data: [DONE]\n\n"
            return

    final = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
    }
    if usage:
        final["usage"] = _usage_dict(usage)
    yield f"data: {json.dumps(final, ensure_ascii=False)}\n\n".encode()
    yield b"data: [DONE]\n\n"

    await _record_usage(None, user, model, usage)


@router.post("/v1/chat/completions")
async def chat_completions(
    payload: ChatCompletionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_api_key_user),
):
    """OpenAI-compatible chat completions authenticated with platform API keys."""
    await quota_service.enforce_quota(db, user)

    model = _resolve_model(payload.model)
    messages = [m.model_dump() for m in payload.messages]
    try:
        check_user_messages(messages)
    except ModerationBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.detail,
        ) from exc
    completion_id = _completion_id()

    if payload.stream:
        return StreamingResponse(
            _stream_openai_chunks(
                completion_id=completion_id,
                model=model,
                messages=messages,
                user=user,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "X-Accel-Buffering": "no",
            },
        )

    content, usage = await _run_chat(messages, model)
    await _record_usage(db, user, model, usage)

    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": _usage_dict(usage),
    }
