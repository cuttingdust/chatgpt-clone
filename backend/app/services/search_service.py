"""Web search via Tavily (Phase 5.B) with mock fallback."""

from __future__ import annotations

import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TAVILY_URL = "https://api.tavily.com/search"


def _format_results(query: str, items: list[dict]) -> str:
    lines = [f"搜索「{query}」共 {len(items)} 条结果：", ""]
    for i, item in enumerate(items, 1):
        title = item.get("title") or "无标题"
        url = item.get("url") or ""
        snippet = (item.get("content") or item.get("snippet") or "").strip()
        lines.append(f"{i}. **{title}**")
        if url:
            lines.append(f"   {url}")
        if snippet:
            lines.append(f"   {snippet[:280]}")
        lines.append("")
    return "\n".join(lines).strip()


def mock_web_search(query: str) -> str:
    items = [
        {
            "title": f"Mock 百科 — {query}",
            "url": "https://example.com/mock-1",
            "snippet": f"这是 mock 联网搜索返回，关键词「{query}」。配置 TAVILY_API_KEY 后可走真实搜索。",
        },
        {
            "title": f"Mock 新闻 — {query}",
            "url": "https://example.com/mock-2",
            "snippet": "示例摘要：用于前端工具调用面板与联调，无需外网即可验收。",
        },
    ]
    return _format_results(query, items)


async def tavily_web_search(query: str, *, max_results: int = 5) -> str:
    settings = get_settings()
    api_key = settings.TAVILY_API_KEY
    if not api_key:
        return mock_web_search(query)

    payload = {
        "api_key": api_key,
        "query": query,
        "search_depth": "basic",
        "max_results": max_results,
        "include_answer": False,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            resp = await client.post(_TAVILY_URL, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.exception("tavily search failed")
        raise RuntimeError(f"联网搜索失败: {exc}") from exc

    results = data.get("results") or []
    if not results:
        return f"搜索「{query}」未找到相关结果。"
    items = [
        {
            "title": r.get("title"),
            "url": r.get("url"),
            "snippet": r.get("content"),
        }
        for r in results
    ]
    return _format_results(query, items)


async def web_search(query: str) -> str:
    settings = get_settings()
    if settings.TAVILY_API_KEY:
        return await tavily_web_search(query)
    return mock_web_search(query)


async def check_search_tool() -> tuple[str, str]:
    """Return (status, detail) for health probe."""
    settings = get_settings()
    if not settings.TAVILY_API_KEY:
        sample = mock_web_search("health ping")
        return "ok", "mock mode (TAVILY_API_KEY unset)"
    try:
        out = await tavily_web_search("OpenAI", max_results=1)
        return "ok", out.split("\n", 1)[0][:120]
    except Exception as exc:  # noqa: BLE001
        return "down", str(exc)[:200]
