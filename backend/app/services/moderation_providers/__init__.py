"""Cloud content moderation providers (Phase 6.3)."""

from __future__ import annotations

from app.services.moderation_providers import aliyun, azure, mock

__all__ = ["check_cloud_moderation", "check_provider_health"]


def check_cloud_moderation(text: str, provider: str) -> str | None:
    """Return user-facing block message, or None when content is allowed."""
    if provider == "azure":
        return azure.check_content(text)
    if provider == "aliyun":
        return aliyun.check_content(text)
    raise ValueError(f"unsupported moderation provider: {provider}")


async def check_provider_health(provider: str) -> tuple[str, str | None]:
    if provider == "mock":
        return "ok", "mock heuristics"
    if provider == "azure":
        return await azure.check_health()
    if provider == "aliyun":
        return await aliyun.check_health()
    return "down", f"unknown provider: {provider}"
