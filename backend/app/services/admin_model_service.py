"""Admin model catalog + provider status + enable/disable via Redis."""

from __future__ import annotations

import json

import redis.asyncio as aioredis

from app.core.config import get_settings
from app.services import model_registry

DISABLED_MODELS_KEY = "admin:disabled_model_ids"

PROVIDER_ENV_FIELDS = {
    "deepseek": ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL"),
    "mimo": ("MIMO_API_KEY", "MIMO_BASE_URL"),
    "openai": ("OPENAI_API_KEY", "OPENAI_BASE_URL"),
    "anthropic": ("ANTHROPIC_API_KEY", None),
    "dashscope": ("DASHSCOPE_API_KEY", None),
    "hunyuan": ("HUNYUAN_API_KEY", "HUNYUAN_BASE_URL"),
    "hunyuan_tp": ("HUNYUAN_TOKEN_PLAN_API_KEY", "HUNYUAN_TOKEN_PLAN_BASE_URL"),
}


def _mask_key(raw: str) -> str | None:
    if not raw:
        return None
    if len(raw) <= 4:
        return "••••"
    return f"••••••••{raw[-4:]}"


async def _redis() -> aioredis.Redis:
    settings = get_settings()
    return aioredis.from_url(settings.REDIS_URL, decode_responses=True)


async def get_disabled_model_ids() -> set[str]:
    r = await _redis()
    try:
        raw = await r.get(DISABLED_MODELS_KEY)
        if not raw:
            return set()
        return set(json.loads(raw))
    finally:
        await r.aclose()


async def set_model_enabled(model_id: str, enabled: bool) -> None:
    if not model_registry.is_known_model(model_id):
        raise ValueError("Unknown model")
    disabled = await get_disabled_model_ids()
    if enabled:
        disabled.discard(model_id)
    else:
        disabled.add(model_id)
    r = await _redis()
    try:
        await r.set(DISABLED_MODELS_KEY, json.dumps(sorted(disabled)))
    finally:
        await r.aclose()


def list_providers() -> list[dict]:
    settings = get_settings()
    out: list[dict] = []
    for provider, (key_field, base_field) in PROVIDER_ENV_FIELDS.items():
        raw_key = getattr(settings, key_field, "")
        base_url = getattr(settings, base_field, "") if base_field else None
        out.append(
            {
                "id": provider,
                "label": provider.capitalize(),
                "key_configured": bool(raw_key),
                "key_hint": _mask_key(raw_key),
                "base_url": base_url or None,
            }
        )
    return out


async def list_admin_models() -> list[dict]:
    disabled = await get_disabled_model_ids()
    models = model_registry.list_models()
    for m in models:
        m["enabled"] = m["id"] not in disabled
        if not m["enabled"]:
            m["available"] = False
    return models
