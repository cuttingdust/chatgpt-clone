"""Azure AI Content Safety text moderation (Phase 6.3)."""

from __future__ import annotations

import logging

import httpx

from app.core.config import get_settings
from app.services.moderation_providers import mock

logger = logging.getLogger(__name__)

_API_VERSION = "2024-09-01"
_BLOCK_MESSAGE = "消息包含不当内容，已被 Azure 内容安全拦截。"


class ModerationProviderError(RuntimeError):
    """Cloud moderation provider misconfiguration or upstream failure."""


def _configured() -> bool:
    settings = get_settings()
    return bool(settings.AZURE_CONTENT_SAFETY_ENDPOINT.strip() and settings.AZURE_CONTENT_SAFETY_KEY.strip())


def _use_mock_fallback() -> bool:
    settings = get_settings()
    if settings.MODERATION_MOCK_MODE == "always":
        return True
    if settings.MODERATION_MOCK_MODE == "never":
        return False
    return not _configured()


def _analyze_url() -> str:
    settings = get_settings()
    base = settings.AZURE_CONTENT_SAFETY_ENDPOINT.rstrip("/")
    return f"{base}/contentsafety/text:analyze?api-version={_API_VERSION}"


def _should_block(severity: int) -> bool:
    return severity >= get_settings().AZURE_CONTENT_SAFETY_SEVERITY_THRESHOLD


def check_content(text: str) -> str | None:
    if _use_mock_fallback():
        return mock.check_moderation(text)

    settings = get_settings()
    payload = {
        "text": text,
        "categories": ["Hate", "SelfHarm", "Sexual", "Violence"],
        "outputType": "EightSeverityLevels",
    }
    headers = {
        "Ocp-Apim-Subscription-Key": settings.AZURE_CONTENT_SAFETY_KEY,
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=settings.MODERATION_TIMEOUT_SECONDS) as client:
            resp = client.post(_analyze_url(), headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:  # noqa: BLE001
        logger.exception("azure content safety request failed")
        raise ModerationProviderError(f"Azure 内容安全调用失败: {exc}") from exc

    for item in data.get("categoriesAnalysis") or []:
        severity = int(item.get("severity") or 0)
        if _should_block(severity):
            category = item.get("category") or "unknown"
            return f"{_BLOCK_MESSAGE}（{category}={severity}）"
    return None


async def check_health() -> tuple[str, str | None]:
    if _use_mock_fallback():
        return "ok", "azure mock fallback (AZURE_CONTENT_SAFETY_* unset or MODERATION_MOCK_MODE=always)"

    try:
        check_content("health probe benign text")
    except ModerationProviderError as exc:
        return "down", str(exc)[:200]
    return "ok", f"azure endpoint={get_settings().AZURE_CONTENT_SAFETY_ENDPOINT.rstrip('/')}"
