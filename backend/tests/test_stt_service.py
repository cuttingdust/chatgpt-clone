"""STT / Whisper service tests."""

import pytest

from app.core.config import get_settings
from app.services import stt_service


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_mock_transcribe_when_no_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("STT_MOCK_MODE", "auto")
    _clear_settings()
    text = await stt_service.transcribe_audio(b"fake-audio", lang="zh")
    assert "Mock" in text or "模拟" in text
    _clear_settings()


@pytest.mark.asyncio
async def test_rejects_empty_audio(monkeypatch):
    monkeypatch.setenv("STT_MOCK_MODE", "always")
    _clear_settings()
    with pytest.raises(ValueError, match="为空"):
        await stt_service.transcribe_audio(b"", lang="zh")
    _clear_settings()


@pytest.mark.asyncio
async def test_check_stt_mock(monkeypatch):
    monkeypatch.setenv("STT_MOCK_MODE", "always")
    _clear_settings()
    status, detail = await stt_service.check_stt_tool()
    assert status == "ok"
    assert "mock" in detail.lower()
    _clear_settings()
