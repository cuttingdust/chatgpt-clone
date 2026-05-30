"""Code sandbox smoke (Phase 5.B)."""

from __future__ import annotations

import asyncio
import sys

from app.services.sandbox_service import check_sandbox_tool, run_python


async def _main() -> None:
    status, detail = await check_sandbox_tool()
    print(f"sandbox health: {status} ({detail})")
    if status == "down":
        raise RuntimeError(detail)

    out = await run_python("print('sandbox-smoke-ok')")
    print(out)
    if "sandbox-smoke-ok" not in out:
        raise RuntimeError("unexpected sandbox output")


if __name__ == "__main__":
    try:
        asyncio.run(_main())
        print("OK: sandbox-smoke passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
