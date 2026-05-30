"""Langfuse tracing config tests."""

import pytest

from app.core.config import get_settings
from app.core.langfuse_tracing import (
    AssistantTraceRecorder,
    langfuse_enabled,
    shutdown_langfuse,
)


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _reset_langfuse():
    shutdown_langfuse()
    yield
    shutdown_langfuse()


def test_langfuse_disabled_without_keys(monkeypatch):
    monkeypatch.setenv("LANGFUSE_HOST", "")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "")
    monkeypatch.setenv("LANGFUSE_TRACES_ENABLED", "auto")
    _clear_settings()
    assert langfuse_enabled() is False


def test_langfuse_enabled_with_keys(monkeypatch):
    monkeypatch.setenv("LANGFUSE_HOST", "http://localhost:3100")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setenv("LANGFUSE_TRACES_ENABLED", "auto")
    _clear_settings()
    assert langfuse_enabled() is True


def test_assistant_recorder_noop_when_disabled(monkeypatch):
    monkeypatch.setenv("LANGFUSE_TRACES_ENABLED", "never")
    _clear_settings()
    rec = AssistantTraceRecorder(
        user_id="u1",
        session_id="c1",
        model="mock",
        input_messages=[{"role": "user", "content": "hi"}],
    )
    rec.start()
    rec.record_event({"type": "content", "delta": "hello"})
    rec.finish(status="completed")
