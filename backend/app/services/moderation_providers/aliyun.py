"""Aliyun Green TextModeration (Phase 6.3)."""

from __future__ import annotations

import logging

from app.core.config import get_settings
from app.services.moderation_providers import mock
from app.services.moderation_providers.aliyun_rpc import rpc_post
from app.services.moderation_providers.azure import ModerationProviderError

logger = logging.getLogger(__name__)

_ACTION = "TextModeration"
_VERSION = "2022-03-02"
_BLOCK_MESSAGE = "消息包含不当内容，已被阿里云内容安全拦截。"
_BLOCKED_LEVELS = frozenset({"high", "medium"})


def _configured() -> bool:
    settings = get_settings()
    return bool(settings.ALIYUN_ACCESS_KEY_ID.strip() and settings.ALIYUN_ACCESS_KEY_SECRET.strip())


def _use_mock_fallback() -> bool:
    settings = get_settings()
    if settings.MODERATION_MOCK_MODE == "always":
        return True
    if settings.MODERATION_MOCK_MODE == "never":
        return False
    return not _configured()


def _parse_block_reason(data: dict) -> str | None:
    if int(data.get("Code") or 0) != 200:
        message = data.get("Message") or data.get("Msg") or "unknown error"
        raise ModerationProviderError(f"阿里云内容安全返回错误: {message}")

    payload = data.get("Data") or {}
    risk_level = str(payload.get("RiskLevel") or payload.get("riskLevel") or "").lower()
    if risk_level in _BLOCKED_LEVELS:
        labels = payload.get("Result") or payload.get("Labels") or []
        label_names = []
        for item in labels:
            if isinstance(item, dict):
                label = item.get("Label") or item.get("label")
                if label:
                    label_names.append(str(label))
        suffix = f"（{', '.join(label_names)}）" if label_names else f"（risk={risk_level}）"
        return f"{_BLOCK_MESSAGE}{suffix}"
    return None


def check_content(text: str) -> str | None:
    if _use_mock_fallback():
        return mock.check_moderation(text)

    settings = get_settings()
    try:
        data = rpc_post(
            region=settings.ALIYUN_GREEN_REGION,
            access_key_id=settings.ALIYUN_ACCESS_KEY_ID,
            access_key_secret=settings.ALIYUN_ACCESS_KEY_SECRET,
            action=_ACTION,
            version=_VERSION,
            service=settings.ALIYUN_GREEN_SERVICE,
            service_parameters={"content": text},
            timeout=settings.MODERATION_TIMEOUT_SECONDS,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("aliyun text moderation request failed")
        raise ModerationProviderError(f"阿里云内容安全调用失败: {exc}") from exc

    return _parse_block_reason(data)


async def check_health() -> tuple[str, str | None]:
    if _use_mock_fallback():
        return "ok", "aliyun mock fallback (ALIYUN_ACCESS_KEY_* unset or MODERATION_MOCK_MODE=always)"

    try:
        check_content("health probe benign text")
    except ModerationProviderError as exc:
        return "down", str(exc)[:200]
    region = get_settings().ALIYUN_GREEN_REGION
    return "ok", f"aliyun green region={region} service={get_settings().ALIYUN_GREEN_SERVICE}"
