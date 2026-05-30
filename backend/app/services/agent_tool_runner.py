"""Shared tool-call SSE helpers for agent + FC (Phase 5.B)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from uuid import uuid4

from app.services import image_gen_service

logger = logging.getLogger(__name__)


def tool_result_for_sse(result: Any) -> str:
    if isinstance(result, image_gen_service.ImageGenerateResult):
        return result.url
    return result if isinstance(result, str) else str(result)


async def stream_text_as_content(text: str) -> AsyncIterator[dict[str, Any]]:
    for i in range(0, len(text), 8):
        yield {"type": "content", "delta": text[i : i + 8]}
        await asyncio.sleep(0.015)


async def run_tool_flow(
    *,
    tool_name: str,
    arguments: dict[str, Any],
    run: Callable[[], str | Awaitable[str]],
    format_answer: Callable[[str], str],
) -> AsyncIterator[dict[str, Any]]:
    tool_id = f"{tool_name[:4]}_{uuid4().hex[:8]}"
    yield {
        "type": "tool_call",
        "id": tool_id,
        "name": tool_name,
        "arguments": arguments,
        "phase": "start",
    }
    try:
        outcome = run()
        if asyncio.iscoroutine(outcome):
            result = await outcome
        else:
            result = outcome
        yield {
            "type": "tool_call",
            "id": tool_id,
            "name": tool_name,
            "arguments": arguments,
            "phase": "result",
            "result": tool_result_for_sse(result),
        }
        answer = format_answer(result)
        async for ev in stream_text_as_content(answer):
            yield ev
        p = max(len(str(arguments)) // 3, 1)
        c = max(len(answer) // 3, 1)
        yield {
            "type": "usage",
            "usage": {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c},
        }
    except (ValueError, RuntimeError) as exc:
        logger.warning("tool %s failed: %s", tool_name, exc)
        yield {
            "type": "tool_call",
            "id": tool_id,
            "name": tool_name,
            "arguments": arguments,
            "phase": "result",
            "error": str(exc),
        }
        yield {"type": "error", "message": str(exc)}
