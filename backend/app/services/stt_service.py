"""Speech-to-text via OpenAI Whisper (Phase 5.B) with mock fallback."""

from __future__ import annotations

import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _use_mock() -> bool:
    settings = get_settings()
    mode = settings.STT_MOCK_MODE
    if mode == "always":
        return True
    if mode == "never":
        return False
    return not bool(settings.OPENAI_API_KEY.strip())


def use_mock_mode() -> bool:
    return _use_mock()


def mock_transcribe(*, lang: str = "zh") -> str:
    if lang.lower().startswith("zh"):
        return "（Mock 语音识别）你好，这是后端 Whisper 模拟转写结果。"
    return "(Mock STT) Hello, this is a mock transcription from the backend."


async def transcribe_audio(
    data: bytes,
    *,
    filename: str = "speech.webm",
    content_type: str = "audio/webm",
    lang: str = "zh",
) -> str:
    settings = get_settings()
    if len(data) > settings.STT_MAX_BYTES:
        raise ValueError(f"音频过大（最大 {settings.STT_MAX_BYTES // 1024 // 1024} MiB）")
    if len(data) == 0:
        raise ValueError("音频为空")

    if _use_mock():
        return mock_transcribe(lang=lang)

    api_key = settings.OPENAI_API_KEY.strip()
    base = settings.OPENAI_BASE_URL.rstrip("/")
    url = f"{base}/audio/transcriptions"

    files = {"file": (filename, data, content_type or "application/octet-stream")}
    form = {"model": settings.WHISPER_MODEL, "language": lang[:2]}
    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            resp = await client.post(url, data=form, files=files, headers=headers)
            resp.raise_for_status()
            payload = resp.json()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:200]
        logger.exception("whisper transcription HTTP error")
        raise RuntimeError(f"语音识别失败: {detail}") from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("whisper transcription failed")
        raise RuntimeError(f"语音识别失败: {exc}") from exc

    text = (payload.get("text") or "").strip()
    if not text:
        raise RuntimeError("语音识别未返回文本")
    return text


async def check_stt_tool() -> tuple[str, str]:
    """Return (status, detail) for health probe."""
    if _use_mock():
        sample = mock_transcribe()
        return "ok", f"mock mode ({sample[:40]}…)"
    settings = get_settings()
    if not settings.OPENAI_API_KEY.strip():
        return "down", "OPENAI_API_KEY unset"
    return "ok", f"whisper model={settings.WHISPER_MODEL}"
