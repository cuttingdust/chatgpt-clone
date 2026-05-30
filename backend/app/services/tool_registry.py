"""Built-in tool registry for agent intent + function calling (Phase 5.B)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from app.services import search_service
from app.services.tool_service import (
    CALCULATOR_TOOL_SCHEMA,
    WEB_SEARCH_TOOL_SCHEMA,
    execute_tool,
    extract_calculator_expression,
    extract_search_query,
)

logger = logging.getLogger(__name__)

IntentDetector = Callable[[str], str | None]
ToolHandler = Callable[[dict[str, Any]], str | Awaitable[str]]
AnswerFormatter = Callable[[str], str]


@dataclass(frozen=True)
class RegisteredTool:
    name: str
    schema: dict[str, Any]
    handler: ToolHandler
    format_answer: AnswerFormatter
    detect_intent: IntentDetector | None = None
    fc_enabled: bool = field(default=True)


_REGISTRY: dict[str, RegisteredTool] = {}
_BOOTSTRAPPED = False


def _ensure_bootstrapped() -> None:
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return
    _BOOTSTRAPPED = True

    register_tool(
        RegisteredTool(
            name="calculator",
            schema=CALCULATOR_TOOL_SCHEMA,
            handler=lambda args: execute_tool("calculator", args),
            format_answer=lambda result: f"**结果** = **{result}**",
            detect_intent=extract_calculator_expression,
            fc_enabled=True,
        )
    )

    async def _web_search(args: dict[str, Any]) -> str:
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query is required")
        return await search_service.web_search(query.strip())

    register_tool(
        RegisteredTool(
            name="web_search",
            schema=WEB_SEARCH_TOOL_SCHEMA,
            handler=_web_search,
            format_answer=lambda result: result,
            detect_intent=extract_search_query,
            fc_enabled=True,
        )
    )


def register_tool(spec: RegisteredTool) -> None:
    _REGISTRY[spec.name] = spec


def list_tools(*, fc_only: bool = False) -> list[RegisteredTool]:
    _ensure_bootstrapped()
    tools = list(_REGISTRY.values())
    if fc_only:
        tools = [t for t in tools if t.fc_enabled]
    return tools


def get_tool_schemas(*, fc_only: bool = False) -> list[dict[str, Any]]:
    return [t.schema for t in list_tools(fc_only=fc_only)]


def get_tool(name: str) -> RegisteredTool | None:
    _ensure_bootstrapped()
    return _REGISTRY.get(name)


def match_intent(user_text: str) -> tuple[str, dict[str, Any]] | None:
    """Regex/fast-path intent for registered tools (calculator, web_search)."""
    _ensure_bootstrapped()
    text = user_text.strip()
    if not text:
        return None
    for tool in _REGISTRY.values():
        if not tool.detect_intent:
            continue
        matched = tool.detect_intent(text)
        if not matched:
            continue
        if tool.name == "calculator":
            return tool.name, {"expression": matched}
        if tool.name == "web_search":
            return tool.name, {"query": matched}
    return None


async def dispatch_tool(name: str, arguments: dict[str, Any]) -> str:
    tool = get_tool(name)
    if tool is None:
        raise ValueError(f"Unknown tool: {name}")
    outcome = tool.handler(arguments)
    if asyncio.iscoroutine(outcome):
        return await outcome
    return outcome


def format_tool_answer(name: str, result: str, arguments: dict[str, Any]) -> str:
    tool = get_tool(name)
    if tool is None:
        return result
    if name == "calculator":
        expr = arguments.get("expression", "")
        return f"**{expr}** = **{result}**"
    return tool.format_answer(result)
