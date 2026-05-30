"""Input moderation and prompt-injection detection (Phase 6.3)."""

from __future__ import annotations

from typing import Literal

from app.core.config import get_settings
from app.services.moderation_providers import check_cloud_moderation, check_provider_health
from app.services.moderation_providers import mock as mock_provider
from app.services.moderation_providers.azure import ModerationProviderError

BlockReason = Literal["injection", "moderation"]

ASSISTANT_MODERATION_FALLBACK = "抱歉，生成的内容未通过安全审核，无法展示。"


class ModerationBlockedError(Exception):
    """Raised when user input fails moderation or injection checks."""

    def __init__(self, reason: BlockReason, detail: str) -> None:
        self.reason = reason
        self.detail = detail
        super().__init__(detail)


def _mode_enabled(mode: str) -> bool:
    return mode in ("auto", "always")


def input_moderation_enabled() -> bool:
    settings = get_settings()
    return _mode_enabled(settings.CONTENT_MODERATION_ENABLED)


def output_moderation_enabled() -> bool:
    settings = get_settings()
    mode = settings.CONTENT_MODERATION_OUTPUT_ENABLED
    if mode == "never":
        return False
    if mode == "always":
        return True
    return input_moderation_enabled()


def prompt_injection_enabled() -> bool:
    settings = get_settings()
    return _mode_enabled(settings.PROMPT_INJECTION_ENABLED)


def security_input_checks_enabled() -> bool:
    return input_moderation_enabled() or prompt_injection_enabled()


def _provider() -> str:
    return get_settings().MODERATION_PROVIDER.strip().lower() or "mock"


def check_user_text(text: str, *, source: str = "chat") -> None:
    """Validate user text before LLM call. Raises ModerationBlockedError when blocked."""
    if not security_input_checks_enabled():
        return

    stripped = (text or "").strip()
    if not stripped:
        return

    provider = _provider()

    if prompt_injection_enabled():
        detail = mock_provider.check_injection(stripped)
        if detail:
            from app.core.metrics import record_security_block

            record_security_block("injection", source=source)
            raise ModerationBlockedError("injection", detail)

    if input_moderation_enabled():
        try:
            if provider == "mock":
                detail = mock_provider.check_moderation(stripped)
            else:
                detail = check_cloud_moderation(stripped, provider)
        except ModerationProviderError as exc:
            from app.core.metrics import record_security_block

            record_security_block("moderation", source=source)
            raise ModerationBlockedError("moderation", str(exc)) from exc

        if detail:
            from app.core.metrics import record_security_block

            record_security_block("moderation", source=source)
            raise ModerationBlockedError("moderation", detail)


def check_assistant_text(text: str, *, source: str = "assistant") -> None:
    """Validate assistant output before persist/display. Moderation only (no injection)."""
    if not output_moderation_enabled():
        return

    stripped = (text or "").strip()
    if not stripped:
        return

    provider = _provider()
    try:
        if provider == "mock":
            detail = mock_provider.check_moderation(stripped)
        else:
            detail = check_cloud_moderation(stripped, provider)
    except ModerationProviderError as exc:
        from app.core.metrics import record_security_block

        record_security_block("moderation", source=source)
        raise ModerationBlockedError("moderation", str(exc)) from exc

    if detail:
        from app.core.metrics import record_security_block

        record_security_block("moderation", source=source)
        raise ModerationBlockedError("moderation", detail)


def filter_assistant_text(text: str, *, source: str = "assistant") -> str:
    """Return text or a safe fallback when output moderation blocks."""
    try:
        check_assistant_text(text, source=source)
    except ModerationBlockedError:
        return ASSISTANT_MODERATION_FALLBACK
    return text


def check_user_messages(messages: list[dict], *, source: str = "openai_compat") -> None:
    """Scan OpenAI-style message list — all user string contents."""
    for msg in messages:
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        if isinstance(content, str):
            check_user_text(content, source=source)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    text = part.get("text")
                    if isinstance(text, str):
                        check_user_text(text, source=source)


async def check_moderation_health() -> tuple[str, str | None]:
    """Return (status, detail) for /health/security."""
    settings = get_settings()
    if not security_input_checks_enabled() and not output_moderation_enabled():
        return "degraded", "input/output checks disabled"

    try:
        check_user_text("health probe", source="health")
    except ModerationBlockedError as exc:
        return "down", f"input health probe blocked: {exc.detail}"

    try:
        check_assistant_text("health probe output", source="health")
    except ModerationBlockedError as exc:
        return "down", f"output health probe blocked: {exc.detail}"

    provider_status = await check_provider_health(_provider())
    out_flag = "on" if output_moderation_enabled() else "off"
    return provider_status[0], f"{provider_status[1]}; output_moderation={out_flag}"
