"""Text-to-image via DALL·E (LiteLLM) with mock + MinIO storage (Phase 5.B)."""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import re
import uuid
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.services import storage_service

logger = logging.getLogger(__name__)

# 1×1 PNG placeholder for mock mode
_MOCK_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)

_IMAGE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"^/(?:draw|image|img)\s+(?P<prompt>.+)$", re.I),
    re.compile(r"^(?:生成图片|画图|文生图)[：:\s]+(?P<prompt>.+)$", re.I),
]


@dataclass(frozen=True)
class ImageGenerateResult:
    url: str
    prompt: str
    mock: bool
    object_key: str | None


def is_enabled() -> bool:
    settings = get_settings()
    if settings.IMAGE_GEN_ENABLED == "never":
        return False
    if settings.IMAGE_GEN_ENABLED == "always":
        return True
    return True


def use_mock_mode() -> bool:
    settings = get_settings()
    mode = settings.IMAGE_GEN_MOCK_MODE
    if mode == "always":
        return True
    if mode == "never":
        return False
    if settings.ENV in ("test",):
        return True
    return not bool(settings.OPENAI_API_KEY)


def extract_image_prompt(user_text: str) -> str | None:
    if not is_enabled():
        return None
    text = user_text.strip()
    if not text:
        return None
    for pattern in _IMAGE_PATTERNS:
        match = pattern.match(text)
        if match:
            prompt = match.group("prompt").strip()
            if len(prompt) >= 3:
                return prompt
    return None


def _validate_prompt(prompt: str) -> str:
    cleaned = prompt.strip()
    if len(cleaned) < 3:
        raise ValueError("提示词过短")
    max_chars = get_settings().IMAGE_GEN_MAX_PROMPT_CHARS
    if len(cleaned) > max_chars:
        return cleaned[:max_chars]
    return cleaned


async def _generate_bytes(prompt: str) -> tuple[bytes, bool]:
    if use_mock_mode():
        return _MOCK_PNG, True

    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("未配置 OPENAI_API_KEY，无法调用 DALL·E")

    try:
        import litellm
    except ImportError as exc:
        raise RuntimeError(f"litellm 未安装: {exc}") from exc

    model = settings.IMAGE_GEN_MODEL
    timeout = settings.IMAGE_GEN_TIMEOUT_SECONDS

    async def _call() -> bytes:
        response = await litellm.aimage_generation(
            model=model,
            prompt=prompt,
            size=settings.IMAGE_GEN_SIZE,
            n=1,
            timeout=timeout,
            api_key=settings.OPENAI_API_KEY,
            api_base=settings.OPENAI_BASE_URL or None,
        )
        item = response.data[0]
        if getattr(item, "b64_json", None):
            return base64.b64decode(item.b64_json)
        url = getattr(item, "url", None)
        if not url:
            raise RuntimeError("图像 API 未返回 url 或 b64_json")
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content

    try:
        data = await asyncio.wait_for(_call(), timeout=timeout + 5)
    except TimeoutError as exc:
        raise RuntimeError(f"文生图超时 ({timeout}s)") from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("image generation failed")
        raise RuntimeError(f"文生图失败: {exc}") from exc

    return data, False


def _store_image(data: bytes) -> tuple[str, str]:
    """Upload to MinIO; return (public_url, object_key)."""
    storage_service.ensure_bucket()
    image_id = uuid.uuid4().hex
    object_key = storage_service.generated_image_object_key(image_id)
    storage_service.put_object(
        object_key,
        io.BytesIO(data),
        length=len(data),
        content_type="image/png",
    )
    return storage_service.public_url(object_key), object_key


def _data_url(data: bytes, content_type: str = "image/png") -> str:
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{content_type};base64,{encoded}"


async def generate_image(prompt: str) -> ImageGenerateResult:
    if not is_enabled():
        raise RuntimeError("文生图未启用")
    cleaned = _validate_prompt(prompt)
    data, is_mock = await _generate_bytes(cleaned)

    try:
        url, object_key = _store_image(data)
    except Exception as exc:  # noqa: BLE001
        if is_mock:
            logger.warning("MinIO upload failed in mock image gen, using data URL: %s", exc)
            return ImageGenerateResult(
                url=_data_url(data),
                prompt=cleaned,
                mock=True,
                object_key=None,
            )
        raise RuntimeError(f"图像存储失败: {exc}") from exc

    return ImageGenerateResult(url=url, prompt=cleaned, mock=is_mock, object_key=object_key)


async def check_image_gen_tool() -> tuple[str, str]:
    if not is_enabled():
        return "degraded", "image_gen disabled (IMAGE_GEN_ENABLED=never)"
    try:
        result = await generate_image("health check placeholder icon")
        mode = "mock" if result.mock else "dall-e"
        return "ok", f"{mode} url={result.url[:80]}{'…' if len(result.url) > 80 else ''}"
    except Exception as exc:  # noqa: BLE001
        return "down", str(exc)[:200]
