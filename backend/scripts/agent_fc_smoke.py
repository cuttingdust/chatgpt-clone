"""Agent function-calling smoke (Phase 5.B)."""

from __future__ import annotations

import asyncio
import sys

from app.services.fc_service import check_fc_tool
from app.services.tool_registry import get_tool_schemas, list_tools, match_intent


async def _main() -> None:
    tools = list_tools(fc_only=True)
    print(f"  registered: {', '.join(t.name for t in tools)}")
    print(f"  schemas: {len(get_tool_schemas(fc_only=True))}")

    calc = match_intent("计算 1+1")
    if calc != ("calculator", {"expression": "1+1"}):
        raise RuntimeError(f"intent mismatch: {calc}")

    status, detail = await check_fc_tool()
    print(f"health: {status} ({detail})")
    if status == "down":
        raise RuntimeError(detail)


if __name__ == "__main__":
    try:
        print("→ agent FC registry")
        asyncio.run(_main())
        print("OK: agent-fc-smoke passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
