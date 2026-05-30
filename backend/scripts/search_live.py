"""Tavily web search live probe (requires TAVILY_API_KEY in .env)."""

from __future__ import annotations

import asyncio
import sys

from app.core.config import get_settings
from app.services.search_service import check_search_tool, web_search


async def _main() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]
    settings = get_settings()
    if not settings.TAVILY_API_KEY.strip():
        raise RuntimeError(
            "TAVILY_API_KEY unset — get one at https://tavily.com and add to .env"
        )

    status, detail = await check_search_tool()
    print(f"health: {status} ({detail[:120]}{'…' if len(detail) > 120 else ''})")
    if status == "down":
        raise RuntimeError(detail)

    query = "LiteLLM Python library"
    print(f"→ web_search({query!r})")
    result = await web_search(query)
    if "example.com/mock" in result:
        raise RuntimeError("still mock — check TAVILY_API_KEY")
    print(result[:400] + ("…" if len(result) > 400 else ""))
    if "Mock 百科" in result:
        raise RuntimeError("unexpected mock result")


if __name__ == "__main__":
    try:
        print("→ Tavily web search live")
        asyncio.run(_main())
        print("OK: search-live passed")
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise
