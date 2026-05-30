"""Hy Token Plan live API probe (requires HUNYUAN_TOKEN_PLAN_API_KEY in .env)."""

from __future__ import annotations

import asyncio
import sys

from app.core.config import get_settings
from app.services.hunyuan_token_plan_service import (
    check_token_plan_tool,
    resolve_api_key,
    resolve_base_url,
    use_mock_mode,
)
from app.services.llm_service import _litellm_model_id, should_use_mock, stream_chat


async def _probe_chat() -> None:
    model = "tokenplan/hy3-preview"
    if should_use_mock(model):
        raise RuntimeError("token plan still in mock mode — set HUNYUAN_TOKEN_PLAN_MOCK_MODE=never and sk-tp- key")

    print(f"→ litellm model={_litellm_model_id(model)}")
    print(f"→ base={resolve_base_url()}")
    print(f"→ key prefix={resolve_api_key()[:12]}…")

    chunks: list[str] = []
    async for ev in stream_chat(
        [{"role": "user", "content": "你好，请用一句话介绍你自己（Hy3 preview）。"}],
        model,
    ):
        if ev.get("type") == "content":
            chunks.append(ev.get("delta", ""))
        elif ev.get("type") == "error":
            raise RuntimeError(ev.get("message", "unknown error"))

    reply = "".join(chunks).strip()
    if not reply:
        raise RuntimeError("empty reply from hy3-preview")
    print(f"→ reply ({len(reply)} chars): {reply[:200]}{'…' if len(reply) > 200 else ''}")


async def _main() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]
    status, detail = await check_token_plan_tool()
    print(f"health: {status} ({detail})")
    if status == "down":
        raise RuntimeError(detail)
    if use_mock_mode():
        raise RuntimeError("mock mode — check HUNYUAN_TOKEN_PLAN_* env")
    await _probe_chat()


if __name__ == "__main__":
    try:
        print("→ Hy Token Plan live (hy3-preview)")
        asyncio.run(_main())
        print("OK: token-plan-live passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
