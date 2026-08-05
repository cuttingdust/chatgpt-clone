"""
LLM model registry — single source of truth for which models are exposed
in the UI and what their capabilities are.

A model is `available` when either:
- the corresponding provider API key is set in settings, OR
- `LLM_MOCK_MODE` is `always` (mock fallback works for any model id)

The registry is intentionally hard-coded for now. A later phase will move
this to Postgres + an admin UI.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class ModelInfo:
    id: str  # LiteLLM model string, e.g. "deepseek/deepseek-v4-flash"
    label: str
    provider: str
    supports_reasoning: bool
    supports_vision: bool
    context_window: int
    description: str


_REGISTRY: list[ModelInfo] = [
    ModelInfo(
        id="deepseek/deepseek-v4-flash",
        label="DeepSeek V4 Flash",
        provider="deepseek",
        supports_reasoning=True,
        supports_vision=False,
        context_window=1_048_576,
        description="DeepSeek V4 高速版，支持思考/非思考双模式，适合日常对话与低延迟任务。",
    ),
    ModelInfo(
        id="deepseek/deepseek-v4-pro",
        label="DeepSeek V4 Pro",
        provider="deepseek",
        supports_reasoning=True,
        supports_vision=False,
        context_window=1_048_576,
        description="DeepSeek V4 旗舰版，支持思考/非思考双模式，适合复杂推理、代码与 Agent。",
    ),
    ModelInfo(
        id="mimo/mimo-v2.5",
        label="小米 MiMo V2.5",
        provider="mimo",
        supports_reasoning=True,
        supports_vision=True,
        context_window=262_144,
        description="小米多模态模型，支持图片理解、推理、代码与 Agent。",
    ),
    ModelInfo(
        id="openai/gpt-4o-mini",
        label="GPT-4o mini",
        provider="openai",
        supports_reasoning=False,
        supports_vision=True,
        context_window=128_000,
        description="OpenAI 性价比之选,常规对话、改写、翻译。",
    ),
    ModelInfo(
        id="openai/gpt-4o",
        label="GPT-4o",
        provider="openai",
        supports_reasoning=False,
        supports_vision=True,
        context_window=128_000,
        description="OpenAI 多模态主力,综合能力强。",
    ),
    ModelInfo(
        id="anthropic/claude-3-5-sonnet-20241022",
        label="Claude 3.5 Sonnet",
        provider="anthropic",
        supports_reasoning=False,
        supports_vision=True,
        context_window=200_000,
        description="Anthropic 旗舰,长上下文、写作与代码强。",
    ),
    ModelInfo(
        id="dashscope/qwen-plus",
        label="通义千问 Plus",
        provider="dashscope",
        supports_reasoning=False,
        supports_vision=False,
        context_window=131_000,
        description="阿里通义千问,中文优秀、价格便宜。",
    ),
    ModelInfo(
        id="dashscope/qwen-vl-max",
        label="Qwen-VL Max",
        provider="dashscope",
        supports_reasoning=False,
        supports_vision=True,
        context_window=32_000,
        description="阿里通义千问视觉旗舰,图片理解、OCR、图表分析。",
    ),
    ModelInfo(
        id="dashscope/qwen2.5-vl-72b-instruct",
        label="Qwen2.5-VL 72B",
        provider="dashscope",
        supports_reasoning=False,
        supports_vision=True,
        context_window=128_000,
        description="Qwen2.5 多模态指令模型,复杂视觉推理与文档理解。",
    ),
    ModelInfo(
        id="hunyuan/hunyuan-turbos-latest",
        label="混元 TurboS",
        provider="hunyuan",
        supports_reasoning=False,
        supports_vision=False,
        context_window=128_000,
        description="腾讯混元快速对话模型,OpenAI 兼容 API。",
    ),
    ModelInfo(
        id="hunyuan/hunyuan-t1-vision-20250916",
        label="混元 T1 Vision",
        provider="hunyuan",
        supports_reasoning=True,
        supports_vision=True,
        context_window=128_000,
        description="腾讯混元视觉理解模型,支持图片问答。",
    ),
    ModelInfo(
        id="tokenplan/hy3-preview",
        label="Hy3 Preview (Token Plan)",
        provider="hunyuan_tp",
        supports_reasoning=True,
        supports_vision=False,
        context_window=128_000,
        description="TokenHub Hy Token Plan 订阅网关(sk-tp-*),深度思考 + 文本生成。",
    ),
]


def _configured_deepseek_model() -> ModelInfo | None:
    """Expose a gateway-specific DeepSeek model configured through the environment."""
    raw = get_settings().DEEPSEEK_MODEL.strip()
    if not raw:
        return None
    model_id = raw if raw.startswith("deepseek/") else f"deepseek/{raw}"
    if any(model.id == model_id for model in _REGISTRY):
        return None
    name = model_id.split("/", 1)[1]
    lowered = name.lower()
    return ModelInfo(
        id=model_id,
        label=f"{name} (configured)",
        provider="deepseek",
        supports_reasoning=(
            "reasoner" in lowered
            or "r1" in lowered
            or "deepseek-v4" in lowered
        ),
        supports_vision=False,
        context_window=1_048_576 if "deepseek-v4" in lowered else 64_000,
        description="通过 DEEPSEEK_BASE_URL 配置的 OpenAI-compatible DeepSeek 模型。",
    )


def _models() -> list[ModelInfo]:
    configured = _configured_deepseek_model()
    return ([configured] if configured else []) + _REGISTRY


def _provider_has_key(provider: str) -> bool:
    settings = get_settings()
    field = {
        "deepseek": "DEEPSEEK_API_KEY",
        "mimo": "MIMO_API_KEY",
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "dashscope": "DASHSCOPE_API_KEY",
        "hunyuan": "HUNYUAN_API_KEY",
        "hunyuan_tp": "HUNYUAN_TOKEN_PLAN_API_KEY",
    }.get(provider)
    if not field:
        return False
    return bool(getattr(settings, field, ""))


def list_models() -> list[dict]:
    """Return JSON-friendly list. `available=True` means UI can pick it."""
    settings = get_settings()
    mock_mode = settings.LLM_MOCK_MODE
    out: list[dict] = []
    for m in _models():
        if mock_mode == "always":
            available = True
            mock = True
        elif mock_mode == "never":
            available = _provider_has_key(m.provider)
            mock = False
        else:  # auto
            has_key = _provider_has_key(m.provider)
            available = True  # mock fallback covers no-key case
            mock = not has_key
        out.append(
            {
                "id": m.id,
                "label": m.label,
                "provider": m.provider,
                "supports_reasoning": m.supports_reasoning,
                "supports_vision": m.supports_vision,
                "context_window": m.context_window,
                "description": m.description,
                "available": available,
                "mock": mock,
            }
        )
    return out


def get_model_ids() -> set[str]:
    return {m.id for m in _models()}


def is_known_model(model_id: str) -> bool:
    return model_id in get_model_ids()


def supports_vision(model_id: str) -> bool:
    for m in _models():
        if m.id == model_id:
            return m.supports_vision
    return False


def default_model_id() -> str:
    return get_settings().DEFAULT_LLM_MODEL
