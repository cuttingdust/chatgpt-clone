"""Emit a test trace to Langfuse (make langfuse-smoke)."""

from __future__ import annotations

import sys

from app.core.langfuse_tracing import get_langfuse, langfuse_enabled


def main() -> int:
    if not langfuse_enabled():
        print("FAIL: Langfuse disabled — set LANGFUSE_HOST + LANGFUSE_PUBLIC_KEY + LANGFUSE_SECRET_KEY")
        return 1
    client = get_langfuse()
    assert client is not None
    from langfuse.types import TraceContext

    trace_id = client.create_trace_id(seed="langfuse-smoke")
    generation = client.start_observation(
        trace_context=TraceContext(trace_id=trace_id),
        name="ping",
        as_type="generation",
        model="mock",
        input=[{"role": "user", "content": "ping"}],
        metadata={"session_id": "smoke-session"},
    )
    generation.update(
        output={"content": "pong"},
        usage_details={"input": 1, "output": 1, "total": 2},
    )
    generation.end()
    client.flush()
    print("OK: langfuse-smoke trace sent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
