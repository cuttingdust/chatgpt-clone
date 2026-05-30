"""Text-to-image smoke (Phase 5.B)."""

from __future__ import annotations

import asyncio
import sys

from app.services.image_gen_service import check_image_gen_tool, generate_image


async def _main() -> None:
    status, detail = await check_image_gen_tool()
    print(f"image_gen health: {status} ({detail})")
    if status == "down":
        raise RuntimeError(detail)

    result = await generate_image("smoke test red apple icon")
    print(f"url={result.url[:120]}{'…' if len(result.url) > 120 else ''}")
    print(f"mock={result.mock} prompt={result.prompt!r}")
    if not result.url:
        raise RuntimeError("empty image url")


if __name__ == "__main__":
    try:
        asyncio.run(_main())
        print("OK: image-gen-smoke passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
