"""Function-calling registry + fc_service tests."""

from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services.fc_service import check_fc_tool, should_use_fc
from app.services.tool_registry import (
    dispatch_tool,
    format_tool_answer,
    get_tool_schemas,
    list_tools,
    match_intent,
)


def _clear() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setenv("AGENT_FC_MODE", "auto")
    monkeypatch.setenv("LLM_MOCK_MODE", "always")
    _clear()
    yield
    _clear()


def test_registry_lists_fc_tools():
    names = {t.name for t in list_tools(fc_only=True)}
    assert names == {"calculator", "web_search"}


def test_tool_schemas_openai_format():
    schemas = get_tool_schemas(fc_only=True)
    assert len(schemas) == 2
    for schema in schemas:
        assert schema["type"] == "function"
        assert "name" in schema["function"]


def test_match_intent_calculator():
    matched = match_intent("计算 2+2")
    assert matched == ("calculator", {"expression": "2+2"})


def test_match_intent_calculator_extracts_natural_language_expression():
    matched = match_intent("请计算 12345 乘以 6789，并检查计算过程")
    assert matched == ("calculator", {"expression": "12345 * 6789"})


def test_match_intent_search():
    matched = match_intent("搜索 LiteLLM")
    assert matched == ("web_search", {"query": "LiteLLM"})


@pytest.mark.asyncio
async def test_dispatch_calculator():
    result = await dispatch_tool("calculator", {"expression": "3*3"})
    assert result == "9"


@pytest.mark.asyncio
async def test_dispatch_calculator_sanitizes_provider_arguments():
    result = await dispatch_tool(
        "calculator",
        {"expression": "请计算 12345 乘以 6789，并检查计算过程"},
    )
    assert result == "83810205"


def test_format_calculator_answer():
    text = format_tool_answer("calculator", "9", {"expression": "3*3"})
    assert "**3*3**" in text
    assert "**9**" in text


def test_should_use_fc_disabled_in_mock():
    assert should_use_fc("deepseek/deepseek-v4-flash") is False


def test_should_use_fc_when_never(monkeypatch):
    monkeypatch.setenv("AGENT_FC_MODE", "never")
    monkeypatch.setenv("LLM_MOCK_MODE", "never")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    _clear()
    assert should_use_fc("openai/gpt-4o") is False


@pytest.mark.asyncio
async def test_check_fc_tool():
    status, detail = await check_fc_tool()
    assert status == "ok"
    assert "calculator" in detail
    assert "web_search" in detail


@pytest.mark.asyncio
async def test_fc_stream_falls_back_to_chat(monkeypatch):
    from app.services import fc_service

    async def fake_chat(history, model):
        yield {"type": "content", "delta": "hello"}

    monkeypatch.setattr(fc_service, "stream_chat", fake_chat)
    events = [ev async for ev in fc_service.stream_with_tools([{"role": "user", "content": "hi"}], "deepseek/deepseek-v4-flash")]
    assert any(ev.get("type") == "content" for ev in events)


@pytest.mark.asyncio
async def test_fc_stream_preserves_deepseek_reasoning(monkeypatch):
    import litellm

    from app.services import fc_service

    captured: dict = {}

    async def fake_completion(**kwargs):
        captured.update(kwargs)
        message = SimpleNamespace(
            tool_calls=[], reasoning_content="先分析", content="最终答案"
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)], usage=None
        )

    monkeypatch.setattr(litellm, "acompletion", fake_completion)
    events = [
        event
        async for event in fc_service.stream_with_tools(
            [{"role": "user", "content": "hi"}],
            "deepseek/deepseek-v4-flash",
        )
    ]

    assert events[0] == {"type": "reasoning", "delta": "先分析"}
    assert any(event == {"type": "content", "delta": "最终答案"} for event in events)
    assert captured["extra_body"] == {"thinking": {"type": "enabled"}}
    assert captured["reasoning_effort"] == "high"
    assert "tool_choice" not in captured
