"""Qwen-VL and multimodal vision helpers (Phase 5.B)."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.services import model_registry

QWEN_VL_MODEL_IDS: frozenset[str] = frozenset(
    {
        "dashscope/qwen-vl-max",
        "dashscope/qwen2.5-vl-72b-instruct",
        "dashscope/qwen2-vl-72b-instruct",
    }
)


def is_qwen_vl_model(model_id: str) -> bool:
    return model_id in QWEN_VL_MODEL_IDS


def is_vision_model(model_id: str) -> bool:
    return model_registry.supports_vision(model_id)


def vision_capable_model_labels() -> list[str]:
    return [
        m["label"]
        for m in model_registry.list_models()
        if m.get("supports_vision") and m.get("available")
    ]


def non_vision_image_hint(model_id: str) -> str:
    labels = vision_capable_model_labels()
    names = "、".join(labels[:4]) if labels else "GPT-4o、Qwen-VL Max 等视觉模型"
    return f"[图片附件 — 当前模型不支持 Vision，请切换到 {names}]"


def build_multimodal_probe_content() -> list[dict[str, Any]]:
    """Minimal multimodal payload for health / smoke checks."""
    return [
        {"type": "text", "text": "vision health probe"},
        {
            "type": "image_url",
            "image_url": {
                "url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
            },
        },
    ]


async def check_vision_tool() -> tuple[str, str]:
    """Return (status, detail) for /health/tools/vision."""
    settings = get_settings()
    qwen_models = [m for m in model_registry.list_models() if is_qwen_vl_model(m["id"])]
    if not qwen_models:
        return "down", "no Qwen-VL models registered"

    labels = ", ".join(m["label"] for m in qwen_models)
    has_key = bool(settings.DASHSCOPE_API_KEY.strip())
    mock = settings.LLM_MOCK_MODE == "always" or (settings.LLM_MOCK_MODE == "auto" and not has_key)

    probe = build_multimodal_probe_content()
    if not isinstance(probe, list) or len(probe) < 2:
        return "down", "multimodal probe invalid"

    if mock:
        return "ok", f"mock mode; Qwen-VL ready ({labels})"

    if not has_key:
        return "degraded", f"DASHSCOPE_API_KEY unset; Qwen-VL models: {labels}"

    base = settings.DASHSCOPE_API_BASE or "default"
    return "ok", f"Qwen-VL configured ({labels}); dashscope base={base}"
