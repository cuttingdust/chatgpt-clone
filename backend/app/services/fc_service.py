"""LiteLLM function-calling loop for built-in tools (Phase 5.B MVP)."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.config import get_settings
from app.services.agent_tool_runner import run_tool_flow, stream_text_as_content
from app.services.llm_service import (
    _api_base_for,
    _api_key_for,
    _completion_kwargs,
    _is_deepseek_v4,
    _litellm_model_id,
    should_use_mock,
    stream_chat,
)
from app.services.tool_registry import (
    dispatch_tool,
    format_tool_answer,
    get_tool_schemas,
    list_tools,
)

logger = logging.getLogger(__name__)


def should_use_fc(model: str) -> bool:
    settings = get_settings()
    mode = settings.AGENT_FC_MODE
    if mode == "never":
        return False
    if should_use_mock(model):
        return False
    if mode == "always":
        return True
    return bool(get_tool_schemas(fc_only=True))


async def check_fc_tool() -> tuple[str, str]:
    tools = list_tools(fc_only=True)
    if not tools:
        return "down", "no FC tools registered"
    names = ", ".join(t.name for t in tools)
    mode = get_settings().AGENT_FC_MODE
    return "ok", f"mode={mode}; tools: {names}"


async def stream_with_tools(
    history: list[dict[str, Any]], model: str
) -> AsyncIterator[dict[str, Any]]:
    """One-round LiteLLM tool call; falls back to plain chat on failure."""
    schemas = get_tool_schemas(fc_only=True)
    if not schemas:
        async for ev in stream_chat(history, model):
            yield ev
        return

    try:
        import litellm
    except ImportError as exc:
        logger.warning("fc_service: litellm missing, fallback chat: %s", exc)
        async for ev in stream_chat(history, model):
            yield ev
        return

    api_key = _api_key_for(model)
    api_base = _api_base_for(model)
    timeout = get_settings().LLM_TIMEOUT_SECONDS

    try:
        request_kwargs: dict[str, Any] = {
            "model": _litellm_model_id(model),
            "messages": history,
            "tools": schemas,
            "stream": False,
            "api_key": api_key or None,
            "api_base": api_base,
            "timeout": timeout,
            **_completion_kwargs(model),
        }
        # DeepSeek V4 thinking mode rejects tool_choice; tools alone are enough.
        if not _is_deepseek_v4(model):
            request_kwargs["tool_choice"] = "auto"
        response = await litellm.acompletion(**request_kwargs)
    except Exception as exc:  # noqa: BLE001
        logger.warning("fc_service: acompletion failed, fallback chat: %s", exc)
        async for ev in stream_chat(history, model):
            yield ev
        return

    choice = response.choices[0]
    message = choice.message
    tool_calls = getattr(message, "tool_calls", None) or []

    if not tool_calls:
        reasoning = getattr(message, "reasoning_content", None) or ""
        if reasoning:
            yield {"type": "reasoning", "delta": reasoning}
        content = getattr(message, "content", None) or ""
        if content:
            async for ev in stream_text_as_content(content):
                yield ev
        usage = getattr(response, "usage", None)
        if usage:
            u = usage.model_dump() if hasattr(usage, "model_dump") else dict(usage)
            yield {
                "type": "usage",
                "usage": {
                    "prompt_tokens": u.get("prompt_tokens"),
                    "completion_tokens": u.get("completion_tokens"),
                    "total_tokens": u.get("total_tokens"),
                },
            }
        return

    tc = tool_calls[0]
    fn = getattr(tc, "function", None)
    tool_name = getattr(fn, "name", None) if fn else None
    raw_args = getattr(fn, "arguments", "{}") if fn else "{}"
    try:
        arguments = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args or {})
    except json.JSONDecodeError:
        arguments = {}

    if not tool_name:
        async for ev in stream_chat(history, model):
            yield ev
        return

    logger.info("fc_service: model=%s tool=%s args=%r", model, tool_name, arguments)

    async for ev in run_tool_flow(
        tool_name=tool_name,
        arguments=arguments,
        run=lambda: dispatch_tool(tool_name, arguments),
        format_answer=lambda result: format_tool_answer(tool_name, result, arguments),
    ):
        yield ev
