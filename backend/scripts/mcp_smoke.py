"""MCP smoke checks (Phase 5.B)."""

from __future__ import annotations

import asyncio
import sys

from app.services.mcp_service import call_tool, check_mcp_tool, list_tools


async def _main() -> None:
    status, detail = await check_mcp_tool()
    print(f"mcp health: {status} ({detail})")
    if status == "down":
        raise RuntimeError(detail)

    tools = await list_tools("mock")
    print(f"tools: {', '.join(f'{t.server}.{t.name}' for t in tools)}")

    echo = await call_tool("mock", "echo", {"smoke": True})
    print(f"echo: {echo}")
    if "smoke" not in echo:
        raise RuntimeError("unexpected echo result")


if __name__ == "__main__":
    try:
        asyncio.run(_main())
        print("OK: mcp-smoke passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
