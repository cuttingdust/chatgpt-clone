"""Hy Token Plan smoke (Phase 5.B)."""

from __future__ import annotations

import asyncio
import sys

from app.services import model_registry
from app.services.hunyuan_token_plan_service import check_token_plan_tool, is_token_plan_model
from app.services.llm_service import _litellm_model_id, should_use_mock


async def _main() -> None:
    tp_models = [m for m in model_registry.list_models() if is_token_plan_model(m["id"])]
    if not tp_models:
        raise RuntimeError("no tokenplan/* models in registry")
    for m in tp_models:
        print(f"  {m['id']} -> {_litellm_model_id(m['id'])} mock={should_use_mock(m['id'])}")

    status, detail = await check_token_plan_tool()
    print(f"health: {status} ({detail})")
    if status == "down":
        raise RuntimeError(detail)


if __name__ == "__main__":
    try:
        print("→ token plan models")
        asyncio.run(_main())
        print("OK: token-plan-smoke passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
