"""MCP service unit tests."""

import pytest

from app.core.config import get_settings
from app.services import mcp_service


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_extract_mcp_invocation_echo(monkeypatch):
    monkeypatch.setenv("MCP_MOCK_MODE", "always")
    _clear_settings()
    inv = mcp_service.extract_mcp_invocation('/mcp echo {"message":"hi"}')
    assert inv == ("mock", "echo", {"message": "hi"})
    _clear_settings()


def test_extract_mcp_qualified_server(monkeypatch):
    monkeypatch.setenv("MCP_MOCK_MODE", "always")
    _clear_settings()
    inv = mcp_service.extract_mcp_invocation('/mcp demo.ping {"x":1}')
    assert inv == ("demo", "ping", {"x": 1})
    _clear_settings()


@pytest.mark.asyncio
async def test_mock_call_echo(monkeypatch):
    monkeypatch.setenv("MCP_MOCK_MODE", "always")
    _clear_settings()
    result = await mcp_service.call_tool("mock", "echo", {"k": "v"})
    assert '"k"' in result and "v" in result
    _clear_settings()


@pytest.mark.asyncio
async def test_mock_call_time(monkeypatch):
    monkeypatch.setenv("MCP_MOCK_MODE", "always")
    _clear_settings()
    result = await mcp_service.call_tool("mock", "time", {})
    assert "T" in result
    _clear_settings()


@pytest.mark.asyncio
async def test_check_mcp_mock(monkeypatch):
    monkeypatch.setenv("MCP_MOCK_MODE", "always")
    _clear_settings()
    status, detail = await mcp_service.check_mcp_tool()
    assert status == "ok"
    assert "mock" in detail
    _clear_settings()
