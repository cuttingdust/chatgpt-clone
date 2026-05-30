"""Text-to-speech via Edge TTS (Phase 5.B) with mock fallback."""

from __future__ import annotations

import io
import logging
import wave

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _use_mock() -> bool:
    settings = get_settings()
    mode = settings.TTS_MOCK_MODE
    if mode == "always":
        return True
    if mode == "never":
        return False
    return settings.ENV in ("test",)


def use_mock_mode() -> bool:
    return _use_mock()


def _mock_audio_bytes() -> tuple[bytes, str]:
    """Short silent WAV for offline / CI."""
    buf = io.BytesIO()
    sample_rate = 22050
    duration_sec = 0.15
    n_frames = int(sample_rate * duration_sec)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)
    return buf.getvalue(), "audio/wav"


def prepare_speech_text(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("朗读文本为空")
    max_chars = get_settings().TTS_MAX_CHARS
    if len(cleaned) > max_chars:
        return cleaned[:max_chars]
    return cleaned


async def stream_speech(text: str, *, voice: str | None = None):
    """Yield Edge-TTS audio chunks as they arrive (mock yields 2 WAV chunks)."""
    cleaned = prepare_speech_text(text)

    if _use_mock():
        data, _mime = _mock_audio_bytes()
        mid = max(1, len(data) // 2)
        yield data[:mid]
        if mid < len(data):
            yield data[mid:]
        return

    voice_name = voice or get_settings().EDGE_TTS_VOICE
    try:
        import edge_tts

        communicate = edge_tts.Communicate(cleaned, voice_name)
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                yield chunk["data"]
    except Exception as exc:  # noqa: BLE001
        logger.exception("edge-tts stream failed")
        raise RuntimeError(f"语音合成失败: {exc}") from exc


def stream_content_type() -> str:
    return "audio/wav" if _use_mock() else "audio/mpeg"


async def synthesize_speech(text: str, *, voice: str | None = None) -> tuple[bytes, str]:
    content_type = stream_content_type()
    audio = b""
    async for chunk in stream_speech(text, voice=voice):
        audio += chunk

    if not audio:
        raise RuntimeError("语音合成未返回音频")
    return audio, content_type


async def check_tts_tool() -> tuple[str, str]:
    if _use_mock():
        data, mime = _mock_audio_bytes()
        return "ok", f"mock mode ({mime}, {len(data)} bytes)"
    try:
        audio, mime = await synthesize_speech("测试")
        return "ok", f"edge-tts ({mime}, {len(audio)} bytes)"
    except Exception as exc:  # noqa: BLE001
        return "down", str(exc)[:200]
