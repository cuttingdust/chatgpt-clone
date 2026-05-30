"""MCP (Model Context Protocol) client — external tool servers (Phase 5.B)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MCP_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"^/mcp\s+(?P<qualifier>[a-zA-Z0-9_.-]+)(?:\s+(?P<args>\{.*\}))?\s*$",
        re.I | re.DOTALL,
    ),
    re.compile(
        r"^mcp:\s*(?P<qualifier>[a-zA-Z0-9_.-]+)(?:\s+(?P<args>\{.*\}))?\s*$",
        re.I | re.DOTALL,
    ),
    re.compile(
        r"调用\s*mcp\s+(?P<qualifier>[a-zA-Z0-9_.-]+)(?:\s+(?P<args>\{.*\}))?\s*$",
        re.I | re.DOTALL,
    ),
]

MOCK_SERVER_NAME = "mock"


@dataclass(frozen=True)
class McpServerConfig:
    name: str
    command: str
    args: list[str]
    env: dict[str, str] | None = None


@dataclass(frozen=True)
class McpToolInfo:
    server: str
    name: str
    description: str


def _use_mock() -> bool:
    settings = get_settings()
    mode = settings.MCP_MOCK_MODE
    if mode == "always":
        return True
    if mode == "never":
        return False
    if settings.ENV in ("test",):
        return True
    return len(parse_mcp_servers()) == 0


def use_mock_mode() -> bool:
    return _use_mock()


def is_enabled() -> bool:
    settings = get_settings()
    if settings.MCP_ENABLED == "never":
        return False
    if settings.MCP_ENABLED == "always":
        return True
    return _use_mock() or len(parse_mcp_servers()) > 0


def parse_mcp_servers() -> list[McpServerConfig]:
    raw = get_settings().MCP_SERVERS.strip()
    if not raw or raw == "[]":
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.warning("invalid MCP_SERVERS JSON: %s", exc)
        return []
    if not isinstance(data, list):
        return []

    servers: list[McpServerConfig] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        command = str(item.get("command", "")).strip()
        args_raw = item.get("args") or []
        if not name or not command or not isinstance(args_raw, list):
            continue
        args = [str(a) for a in args_raw]
        env_raw = item.get("env")
        env = {str(k): str(v) for k, v in env_raw.items()} if isinstance(env_raw, dict) else None
        servers.append(McpServerConfig(name=name, command=command, args=args, env=env))
    return servers


def mock_tools() -> list[McpToolInfo]:
    return [
        McpToolInfo(
            server=MOCK_SERVER_NAME,
            name="echo",
            description="Echo JSON arguments (mock MCP tool for dev/CI).",
        ),
        McpToolInfo(
            server=MOCK_SERVER_NAME,
            name="time",
            description="Return current UTC time (mock MCP tool).",
        ),
    ]


def resolve_tool_qualifier(qualifier: str) -> tuple[str, str]:
    cleaned = qualifier.strip()
    if "." in cleaned:
        server, tool = cleaned.split(".", 1)
        return server, tool
    return MOCK_SERVER_NAME, cleaned


def extract_mcp_invocation(user_text: str) -> tuple[str, str, dict[str, Any]] | None:
    if not is_enabled():
        return None
    text = user_text.strip()
    if not text:
        return None
    for pattern in _MCP_PATTERNS:
        match = pattern.match(text)
        if not match:
            continue
        qualifier = match.group("qualifier").strip()
        args_raw = match.group("args")
        arguments: dict[str, Any] = {}
        if args_raw:
            try:
                parsed = json.loads(args_raw.strip())
            except json.JSONDecodeError as exc:
                raise ValueError(f"MCP 参数 JSON 无效: {exc}") from exc
            if not isinstance(parsed, dict):
                raise ValueError("MCP 参数必须是 JSON 对象")
            arguments = parsed
        server, tool = resolve_tool_qualifier(qualifier)
        return server, tool, arguments
    return None


async def _mock_call_tool(tool_name: str, arguments: dict[str, Any]) -> str:
    if tool_name == "echo":
        return json.dumps(arguments, ensure_ascii=False)
    if tool_name == "time":
        return datetime.now(UTC).isoformat()
    raise ValueError(f"未知 mock MCP 工具: {tool_name}")


def _format_tool_result(result: Any) -> str:
    if getattr(result, "isError", False):
        parts = []
        for block in result.content or []:
            text = getattr(block, "text", None)
            parts.append(text if text is not None else str(block))
        raise RuntimeError("\n".join(parts) or "MCP tool returned error")

    parts: list[str] = []
    for block in result.content or []:
        text = getattr(block, "text", None)
        if text is not None:
            parts.append(text)
        else:
            parts.append(str(block))
    return "\n".join(parts).strip() if parts else "(empty MCP result)"


async def _call_stdio_tool(
    server: McpServerConfig,
    tool_name: str,
    arguments: dict[str, Any],
) -> str:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=server.command,
        args=server.args,
        env=server.env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
    return _format_tool_result(result)


def _get_server(name: str) -> McpServerConfig | None:
    for server in parse_mcp_servers():
        if server.name == name:
            return server
    return None


async def list_tools(server_name: str | None = None) -> list[McpToolInfo]:
    if use_mock_mode() and (server_name is None or server_name == MOCK_SERVER_NAME):
        return mock_tools()

    servers = parse_mcp_servers()
    if server_name:
        servers = [s for s in servers if s.name == server_name]
    if not servers:
        return mock_tools() if use_mock_mode() else []

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    out: list[McpToolInfo] = []
    for server in servers:
        params = StdioServerParameters(
            command=server.command,
            args=server.args,
            env=server.env,
        )
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    for tool in listed.tools:
                        out.append(
                            McpToolInfo(
                                server=server.name,
                                name=tool.name,
                                description=(tool.description or "").strip(),
                            )
                        )
        except Exception as exc:  # noqa: BLE001
            logger.warning("list_tools failed server=%s: %s", server.name, exc)
    return out


async def call_tool(server_name: str, tool_name: str, arguments: dict[str, Any]) -> str:
    if not is_enabled():
        raise RuntimeError("MCP 未启用")

    if use_mock_mode() and server_name == MOCK_SERVER_NAME:
        return await _mock_call_tool(tool_name, arguments)

    server = _get_server(server_name)
    if server is None:
        raise ValueError(f"未知 MCP 服务: {server_name}")

    timeout = get_settings().MCP_CALL_TIMEOUT_SECONDS
    try:
        return await asyncio.wait_for(
            _call_stdio_tool(server, tool_name, arguments),
            timeout=timeout,
        )
    except TimeoutError as exc:
        raise RuntimeError(f"MCP 调用超时 ({timeout}s)") from exc


async def check_mcp_tool() -> tuple[str, str]:
    if not is_enabled():
        return "degraded", "MCP disabled (MCP_ENABLED=never)"
    try:
        tools = await list_tools(MOCK_SERVER_NAME if use_mock_mode() else None)
        if not tools:
            return "degraded", "no MCP tools discovered"
        if use_mock_mode():
            sample = await call_tool(MOCK_SERVER_NAME, "echo", {"ping": "ok"})
            return "ok", f"mock ({len(tools)} tools, echo={sample[:40]})"
        names = ", ".join(f"{t.server}.{t.name}" for t in tools[:5])
        suffix = "…" if len(tools) > 5 else ""
        return "ok", f"{len(tools)} tool(s): {names}{suffix}"
    except Exception as exc:  # noqa: BLE001
        return "down", str(exc)[:200]
