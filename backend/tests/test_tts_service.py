"""Edge TTS service tests."""

import pytest

from app.core.config import get_settings
from app.services import tts_service


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.mark.asyncio
async def test_mock_synthesize(monkeypatch):
    monkeypatch.setenv("TTS_MOCK_MODE", "always")
    _clear_settings()
    audio, mime = await tts_service.synthesize_speech("你好世界")
    assert len(audio) > 44
    assert mime == "audio/wav"
    _clear_settings()


@pytest.mark.asyncio
async def test_stream_speech_mock_chunks(monkeypatch):
    monkeypatch.setenv("TTS_MOCK_MODE", "always")
    _clear_settings()
    chunks = [c async for c in tts_service.stream_speech("你好")]
    assert len(chunks) >= 2
    assert sum(len(c) for c in chunks) > 44
    _clear_settings()


@pytest.mark.asyncio
async def test_prepare_rejects_empty(monkeypatch):
    monkeypatch.setenv("TTS_MOCK_MODE", "always")
    _clear_settings()
    with pytest.raises(ValueError, match="为空"):
        tts_service.prepare_speech_text("   ")
    _clear_settings()


@pytest.mark.asyncio
async def test_check_tts_mock(monkeypatch):
    monkeypatch.setenv("TTS_MOCK_MODE", "always")
    _clear_settings()
    status, detail = await tts_service.check_tts_tool()
    assert status == "ok"
    assert "mock" in detail.lower()
    _clear_settings()
