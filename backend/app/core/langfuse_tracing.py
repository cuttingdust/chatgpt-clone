"""Langfuse LLM tracing (Phase 6.2) — optional prompt/generation logging."""

from __future__ import annotations

import logging
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_client = None


def langfuse_enabled() -> bool:
    settings = get_settings()
    mode = settings.LANGFUSE_TRACES_ENABLED
    if mode == "always":
        return True
    if mode == "never":
        return False
    return bool(
        settings.LANGFUSE_HOST.strip()
        and settings.LANGFUSE_PUBLIC_KEY.strip()
        and settings.LANGFUSE_SECRET_KEY.strip()
    )


def get_langfuse():
    """Return Langfuse client or None when disabled."""
    global _client
    if not langfuse_enabled():
        return None
    if _client is None:
        from langfuse import Langfuse

        settings = get_settings()
        _client = Langfuse(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            host=settings.LANGFUSE_HOST.strip().rstrip("/"),
        )
        logger.info("Langfuse tracing enabled", extra={"host": settings.LANGFUSE_HOST})
    return _client


def shutdown_langfuse() -> None:
    global _client
    if _client is not None:
        _client.shutdown()
        _client = None


class AssistantTraceRecorder:
    """Record one assistant SSE turn as a Langfuse generation (SDK v4)."""

    def __init__(
        self,
        *,
        user_id: str,
        session_id: str,
        model: str,
        input_messages: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._client = get_langfuse()
        self._generation = None
        self._user_id = user_id
        self._session_id = session_id
        self._model = model
        self._input_messages = input_messages
        self._metadata = metadata or {}
        self._reasoning: list[str] = []
        self._content: list[str] = []
        self._tool_calls: list[dict[str, Any]] = []
        self._usage: dict[str, Any] | None = None
        self._error: str | None = None

    def start(self) -> None:
        if self._client is None:
            return
        from langfuse.types import TraceContext

        trace_id = self._client.create_trace_id(
            seed=f"{self._session_id}:{self._metadata.get('user_msg_id', '')}",
        )
        trace_context = TraceContext(trace_id=trace_id)
        self._generation = self._client.start_observation(
            trace_context=trace_context,
            name="llm-stream",
            as_type="generation",
            model=self._model,
            input=self._input_messages,
            metadata={
                **self._metadata,
                "user_id": self._user_id,
                "session_id": self._session_id,
            },
        )

    def record_event(self, ev: dict[str, Any]) -> None:
        t = ev.get("type")
        if t == "reasoning":
            self._reasoning.append(str(ev.get("delta", "")))
        elif t == "content":
            self._content.append(str(ev.get("delta", "")))
        elif t == "usage":
            self._usage = ev.get("usage")
        elif t == "error":
            self._error = str(ev.get("message", "unknown error"))
        elif t == "tool_call":
            self._tool_calls.append({k: v for k, v in ev.items() if k != "type"})

    def finish(self, *, status: str) -> None:
        if self._generation is None:
            return
        output: dict[str, Any] = {
            "content": "".join(self._content),
            "status": status,
        }
        if self._reasoning:
            output["reasoning"] = "".join(self._reasoning)
        if self._tool_calls:
            output["tool_calls"] = self._tool_calls
        if self._error:
            output["error"] = self._error

        usage_details = None
        if self._usage:
            prompt_t = int(self._usage.get("prompt_tokens") or 0)
            completion_t = int(self._usage.get("completion_tokens") or 0)
            total_t = int(self._usage.get("total_tokens") or prompt_t + completion_t)
            usage_details = {
                "input": prompt_t,
                "output": completion_t,
                "total": total_t,
            }

        level = "ERROR" if self._error or status != "completed" else "DEFAULT"
        self._generation.update(
            output=output,
            usage_details=usage_details,
            level=level,
        )
        self._generation.end()
        self._client.flush()
