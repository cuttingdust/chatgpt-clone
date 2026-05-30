"""FC live probe via Hy3 preview (requires Token Plan key + AGENT_FC_MODE≠never)."""

from __future__ import annotations

import asyncio
import sys

from app.core.config import get_settings
from app.services.agent_service import stream_agent_reply
from app.services.fc_service import should_use_fc


async def _main() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]
    model = "tokenplan/hy3-preview"
    if not should_use_fc(model):
        print("SKIP: FC disabled or model in mock mode")
        return

    # Avoid regex calculator intent — trigger LiteLLM tools path
    prompt = "Please use the calculator tool to compute 17 times 23. Reply with the numeric result only."
    print(f"→ FC probe model={model}")
    print(f"→ prompt: {prompt[:80]}…")

    events: list[dict] = []
    async for ev in stream_agent_reply([{"role": "user", "content": prompt}], model):
        events.append(ev)
        t = ev.get("type")
        if t == "tool_call":
            print(f"  tool_call: {ev.get('name')} phase={ev.get('phase')}")
        elif t == "content":
            pass
        elif t == "error":
            raise RuntimeError(ev.get("message", "agent error"))

    tool_calls = [e for e in events if e.get("type") == "tool_call"]
    content = "".join(e.get("delta", "") for e in events if e.get("type") == "content")
    print(f"→ tool events: {len(tool_calls)}")
    print(f"→ content: {content[:160]}{'…' if len(content) > 160 else ''}")

    if "391" not in content and not any(
        e.get("result") == "391" for e in tool_calls if e.get("phase") == "result"
    ):
        print("WARN: expected 391 in result — FC or model may not support tools yet")
    else:
        print("OK: calculator result 391 detected")


if __name__ == "__main__":
    try:
        print("→ agent FC live (hy3-preview)")
        asyncio.run(_main())
        print("OK: agent-fc-live finished")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
