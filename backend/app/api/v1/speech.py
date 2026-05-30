"""Speech STT/TTS API (Phase 5.B)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response, StreamingResponse

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.models.user import User
from app.schemas.speech import SpeechSynthesizeRequest, SpeechTranscribeResponse
from app.services import stt_service, tts_service

router = APIRouter(prefix="/speech", tags=["speech"])


@router.post(
    "/transcribe",
    response_model=SpeechTranscribeResponse,
    summary="Transcribe short audio via Whisper (or mock)",
)
async def transcribe_speech(
    file: UploadFile = File(..., description="Audio recording (webm, mp4, wav, …)"),
    language: str = Form(default="zh"),
    user: User = Depends(get_current_user),
):
    _ = user
    settings = get_settings()
    raw = await file.read()
    if len(raw) > settings.STT_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"音频过大（最大 {settings.STT_MAX_BYTES // 1024 // 1024} MiB）",
        )

    content_type = file.content_type or "application/octet-stream"
    filename = file.filename or "speech.webm"
    try:
        text = await stt_service.transcribe_audio(
            raw,
            filename=filename,
            content_type=content_type,
            lang=language or "zh",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return SpeechTranscribeResponse(
        text=text,
        mock=stt_service.use_mock_mode(),
        language=language or "zh",
    )


@router.post(
    "/synthesize",
    summary="Synthesize speech via Edge TTS (or mock)",
    response_class=Response,
)
async def synthesize_speech(
    payload: SpeechSynthesizeRequest,
    user: User = Depends(get_current_user),
):
    _ = user
    try:
        audio, content_type = await tts_service.synthesize_speech(
            payload.text,
            voice=payload.voice,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    headers = {"X-TTS-Mock": "true" if tts_service.use_mock_mode() else "false"}
    return Response(content=audio, media_type=content_type, headers=headers)


@router.post(
    "/synthesize/stream",
    summary="Stream synthesized speech (Edge TTS chunks)",
    response_class=StreamingResponse,
)
async def synthesize_speech_stream(
    payload: SpeechSynthesizeRequest,
    user: User = Depends(get_current_user),
):
    _ = user
    try:
        tts_service.prepare_speech_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    content_type = tts_service.stream_content_type()

    async def audio_generator():
        try:
            async for chunk in tts_service.stream_speech(
                payload.text,
                voice=payload.voice,
            ):
                yield chunk
        except RuntimeError:
            return

    headers = {
        "X-TTS-Mock": "true" if tts_service.use_mock_mode() else "false",
        "Cache-Control": "no-cache",
    }
    return StreamingResponse(
        audio_generator(),
        media_type=content_type,
        headers=headers,
    )
