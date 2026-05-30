"""Tencent Hy Token Plan gateway (TokenHub sk-tp-* — Phase 5.B)."""

from __future__ import annotations

import logging
import re

from app.core.config import get_settings

logger = logging.getLogger(__name__)

TOKEN_PLAN_KEY_PREFIX = "sk-tp-"
DEFAULT_BASE_URL = "https://api.lkeap.cloud.tencent.com/plan/v3"

# Hy Token Plan model IDs (lowercase per Tencent docs)
HY_TOKEN_PLAN_MODEL_IDS: frozenset[str] = frozenset(
    {
        "hy3-preview",
    }
)

_TOKEN_PLAN_MODEL_RE = re.compile(r"^tokenplan/(.+)$", re.I)


def is_token_plan_provider(provider: str) -> bool:
    return provider == "hunyuan_tp"


def is_token_plan_model(model_id: str) -> bool:
    match = _TOKEN_PLAN_MODEL_RE.match(model_id.strip())
    if not match:
        return False
    return match.group(1).lower() in HY_TOKEN_PLAN_MODEL_IDS


def token_plan_model_id(model_id: str) -> str:
    """Registry id tokenplan/hy3-preview → API model id hy3-preview."""
    match = _TOKEN_PLAN_MODEL_RE.match(model_id.strip())
    if not match:
        raise ValueError(f"not a token plan model: {model_id}")
    return match.group(1).lower()


def litellm_model_id(model_id: str) -> str:
    """OpenAI-compatible LiteLLM route for Token Plan."""
    return f"openai/{token_plan_model_id(model_id)}"


def is_enabled() -> bool:
    mode = get_settings().HUNYUAN_TOKEN_PLAN_ENABLED
    if mode == "never":
        return False
    if mode == "always":
        return True
    return True


def is_token_plan_api_key(key: str) -> bool:
    return key.strip().startswith(TOKEN_PLAN_KEY_PREFIX)


def use_mock_mode() -> bool:
    settings = get_settings()
    mode = settings.HUNYUAN_TOKEN_PLAN_MOCK_MODE
    if mode == "always":
        return True
    if mode == "never":
        return False
    if settings.ENV in ("test",):
        return True
    key = settings.HUNYUAN_TOKEN_PLAN_API_KEY.strip()
    if not key:
        return True
    if not is_token_plan_api_key(key):
        logger.warning("HUNYUAN_TOKEN_PLAN_API_KEY set but missing sk-tp- prefix — using mock")
        return True
    return False


def resolve_api_key() -> str:
    return get_settings().HUNYUAN_TOKEN_PLAN_API_KEY.strip()


def resolve_base_url() -> str:
    base = get_settings().HUNYUAN_TOKEN_PLAN_BASE_URL.strip() or DEFAULT_BASE_URL
    return base.rstrip("/")


async def check_token_plan_tool() -> tuple[str, str]:
    """Return (status, detail) for /health/tools/token_plan."""
    if not is_enabled():
        return "degraded", "HUNYUAN_TOKEN_PLAN_ENABLED=never"

    models = ", ".join(sorted(HY_TOKEN_PLAN_MODEL_IDS))
    if use_mock_mode():
        return "ok", f"mock mode; Hy Token Plan ready ({models})"

    key = resolve_api_key()
    if not is_token_plan_api_key(key):
        return "down", "HUNYUAN_TOKEN_PLAN_API_KEY must start with sk-tp-"

    return "ok", f"Hy Token Plan configured base={resolve_base_url()} models={models}"
