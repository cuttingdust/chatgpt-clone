"""Agent loop: detect tool intent, run tools, stream LLM reply (Phase 5.B)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

from app.services import image_gen_service, mcp_service, sandbox_service
from app.services.agent_tool_runner import run_tool_flow
from app.services.fc_service import should_use_fc, stream_with_tools
from app.services.llm_service import stream_chat
from app.services.tool_registry import dispatch_tool, format_tool_answer, match_intent

logger = logging.getLogger(__name__)


def _extract_text_from_content(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return " ".join(p for p in parts if p).strip()
    return str(content)


def _last_user_content(history: list[dict[str, Any]]) -> str:
    for msg in reversed(history):
        if msg.get("role") == "user":
            return _extract_text_from_content(msg.get("content", ""))
    return ""


async def stream_agent_reply(
    history: list[dict[str, Any]], model: str
) -> AsyncIterator[dict[str, Any]]:
    """Yield normalized LLM/agent events (reasoning, content, tool_call, usage, error)."""
    last_user = _last_user_content(history)

    intent = match_intent(last_user)
    if intent:
        tool_name, arguments = intent
        logger.info("agent: %s intent args=%r", tool_name, arguments)

        async def run_intent_tool() -> str:
            return await dispatch_tool(tool_name, arguments)

        def format_intent_answer(result: str) -> str:
            return format_tool_answer(tool_name, result, arguments)

        async for ev in run_tool_flow(
            tool_name=tool_name,
            arguments=arguments,
            run=run_intent_tool,
            format_answer=format_intent_answer,
        ):
            yield ev
        return

    code = sandbox_service.extract_python_run(last_user)
    if code:
        preview = code if len(code) <= 120 else code[:117] + "..."
        logger.info("agent: sandbox python code=%r", preview)
        async for ev in run_tool_flow(
            tool_name="code_sandbox",
            arguments={"language": "python", "code": code},
            run=lambda: sandbox_service.run_python(code),
            format_answer=lambda r: f"**Python 沙箱** 输出：\n\n```\n{r}\n```",
        ):
            yield ev
        return

    image_prompt = image_gen_service.extract_image_prompt(last_user)
    if image_prompt:
        logger.info("agent: image_gen prompt=%r", image_prompt[:80])
        async for ev in run_tool_flow(
            tool_name="image_gen",
            arguments={"prompt": image_prompt},
            run=lambda: image_gen_service.generate_image(image_prompt),
            format_answer=lambda result: (
                f"**文生图完成** ({'mock' if result.mock else 'DALL·E'})\n\n"
                f"![{result.prompt}]({result.url})\n\n"
                f"> {result.prompt}"
            ),
        ):
            yield ev
        return

    try:
        mcp_invocation = mcp_service.extract_mcp_invocation(last_user)
    except ValueError as exc:
        yield {"type": "error", "message": str(exc)}
        return

    if mcp_invocation:
        server, tool, arguments = mcp_invocation
        qualified = f"{server}/{tool}"
        logger.info("agent: mcp intent server=%s tool=%s", server, tool)
        async for ev in run_tool_flow(
            tool_name=f"mcp:{qualified}",
            arguments={"server": server, "tool": tool, **arguments},
            run=lambda: mcp_service.call_tool(server, tool, arguments),
            format_answer=lambda r: f"**MCP `{qualified}`** 结果：\n\n{r}",
        ):
            yield ev
        return

    if should_use_fc(model):
        logger.info("agent: trying function-calling for model=%s", model)
        async for ev in stream_with_tools(history, model):
            yield ev
        return

    async for ev in stream_chat(history, model):
        yield ev
