"""
LLM streaming abstraction.

Yields normalized event dicts of the form:
    {"type": "reasoning", "delta": "..."}
    {"type": "content",   "delta": "..."}
    {"type": "usage",     "usage": {"prompt_tokens": ..., "completion_tokens": ..., "total_tokens": ...}}
    {"type": "error",     "message": "..."}

Two backends:
- real:  delegates to LiteLLM (DeepSeek V4 reasoning_content / Claude thinking / OpenAI)
- mock:  emits a canned reasoning + content stream so dev works without API keys
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


# Map model prefix → required env key (used for auto-mock detection)
_PROVIDER_KEY_MAP = {
    "deepseek": "DEEPSEEK_API_KEY",
    "mimo": "MIMO_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gpt": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "qwen": "DASHSCOPE_API_KEY",
    "dashscope": "DASHSCOPE_API_KEY",
    "hunyuan": "HUNYUAN_API_KEY",
}


def _is_token_plan_model(model: str) -> bool:
    from app.services.hunyuan_token_plan_service import is_token_plan_model

    return is_token_plan_model(model)


def _provider_for(model: str) -> str:
    head = model.split("/", 1)[0].lower()
    return head


def _api_key_for(model: str) -> str:
    if _is_token_plan_model(model):
        from app.services.hunyuan_token_plan_service import resolve_api_key

        return resolve_api_key()
    provider = _provider_for(model)
    env_field = _PROVIDER_KEY_MAP.get(provider, "")
    return getattr(get_settings(), env_field, "") if env_field else ""


def _api_base_for(model: str) -> str | None:
    settings = get_settings()
    if _is_token_plan_model(model):
        from app.services.hunyuan_token_plan_service import resolve_base_url

        return resolve_base_url()
    provider = _provider_for(model)
    if provider == "deepseek":
        return settings.DEEPSEEK_BASE_URL or None
    if provider == "mimo":
        return settings.MIMO_BASE_URL or None
    if provider in ("openai", "gpt"):
        return settings.OPENAI_BASE_URL or None
    if provider == "hunyuan":
        return settings.HUNYUAN_BASE_URL or None
    if provider in ("dashscope", "qwen"):
        return settings.DASHSCOPE_API_BASE or None
    return None


def _litellm_model_id(model: str) -> str:
    """Map internal registry ids to LiteLLM model strings."""
    if _is_token_plan_model(model):
        from app.services.hunyuan_token_plan_service import litellm_model_id as tp_litellm

        return tp_litellm(model)
    if model.startswith("deepseek/"):
        # The retired V3/R1 ids can still be stored in existing conversations.
        # Route only those legacy aliases through the configured gateway model;
        # explicit V4 Flash/Pro selections must remain independently selectable.
        upstream_name = model.split("/", 1)[1]
        if upstream_name in {"deepseek-chat", "deepseek-reasoner"}:
            configured = get_settings().DEEPSEEK_MODEL.strip() or "deepseek-v4-flash"
            return configured if configured.startswith("deepseek/") else f"deepseek/{configured}"
    if model.startswith("mimo/"):
        configured = get_settings().MIMO_MODEL.strip() or model.split("/", 1)[1]
        upstream_name = configured.split("/", 1)[-1]
        # MiMo is exposed by an OpenAI-compatible gateway. LiteLLM's `openai/`
        # prefix selects that protocol while preserving the upstream model name.
        return f"openai/{upstream_name}"
    if model.startswith("hunyuan/"):
        return f"openai/{model.split('/', 1)[1]}"
    return model


def _is_deepseek_v4(model: str) -> bool:
    upstream = _litellm_model_id(model).split("/", 1)[-1].lower()
    return upstream.startswith("deepseek-v4-")


def _completion_kwargs(model: str) -> dict[str, Any]:
    """Provider-specific request controls shared by chat and FC calls."""
    if not _is_deepseek_v4(model):
        return {}
    settings = get_settings()
    kwargs: dict[str, Any] = {
        "extra_body": {"thinking": {"type": settings.DEEPSEEK_THINKING_MODE}},
    }
    if settings.DEEPSEEK_THINKING_MODE == "enabled":
        kwargs["reasoning_effort"] = settings.DEEPSEEK_REASONING_EFFORT
    return kwargs


def should_use_mock(model: str) -> bool:
    settings = get_settings()
    if _is_token_plan_model(model):
        from app.services.hunyuan_token_plan_service import is_enabled, use_mock_mode

        if not is_enabled():
            return True
        return use_mock_mode()
    if settings.LLM_MOCK_MODE == "always":
        return True
    if settings.LLM_MOCK_MODE == "never":
        return False
    return not _api_key_for(model)


# ─────────────────────────── Mock backend ───────────────────────────


_MOCK_REASONING = (
    "好的，让我先理解一下用户的问题。"
    "用户的输入是 {query!r}。\n"
    "我需要给出一个清晰、结构化的回答，"
    "同时考虑到这是一个演示环境（没有真实 LLM 密钥）。\n"
    "因此，我会用一个友好的语气回复，"
    "并提示这是 mock 模式下的占位回答。"
)

_MOCK_CONTENT = (
    "你好！这是来自 **mock LLM** 的回复。\n\n"
    "我收到的最后一条用户消息是：\n\n"
    "> {query}\n\n"
    "目前后端尚未配置真实的 LLM API key，因此走的是占位回路。\n"
    "你可以：\n\n"
    "1. 在 `.env` 中设置 `DEEPSEEK_API_KEY` 等密钥；\n"
    "2. 把 `LLM_MOCK_MODE` 设为 `never` 强制走真实链路；\n"
    "3. 保持现状继续开发前端联调。\n\n"
    "```python\n"
    "print('hello from mock llm')\n"
    "```"
)


async def _mock_stream(messages: list[dict[str, Any]]) -> AsyncIterator[dict[str, Any]]:
    last_user_msg = next(
        (m for m in reversed(messages) if m.get("role") == "user"),
        None,
    )
    last_user_raw = last_user_msg.get("content", "") if last_user_msg else ""
    has_image = isinstance(last_user_raw, list) and any(
        isinstance(p, dict) and p.get("type") == "image_url" for p in last_user_raw
    )
    if isinstance(last_user_raw, list):
        last_user = " ".join(
            str(p.get("text", ""))
            for p in last_user_raw
            if isinstance(p, dict) and p.get("type") == "text"
        ).strip() or "(图片)"
    else:
        last_user = str(last_user_raw)

    if has_image:
        image_count = sum(
            1
            for p in last_user_raw
            if isinstance(p, dict) and p.get("type") == "image_url"
        )
        content_text = (
            "你好！这是 **mock Vision** 回复。\n\n"
            f"我收到了 **{image_count} 张图片**。\n\n"
            f"文字部分：{last_user[:200]}\n\n"
            "配置真实 API key 并选择 GPT-4o / Qwen-VL Max 等视觉模型后，可走真实多模态链路。"
        )
        for i in range(0, len(content_text), 8):
            yield {"type": "content", "delta": content_text[i : i + 8]}
            await asyncio.sleep(0.02)
        p = 100
        c = len(content_text) // 3
        yield {
            "type": "usage",
            "usage": {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c},
        }
        return

    reasoning_text = _MOCK_REASONING.format(query=last_user[:80])
    content_text = _MOCK_CONTENT.format(query=last_user[:200])

    # Stream reasoning by char chunks
    for i in range(0, len(reasoning_text), 6):
        yield {"type": "reasoning", "delta": reasoning_text[i : i + 6]}
        await asyncio.sleep(0.02)

    # Stream content by word-ish chunks
    for i in range(0, len(content_text), 8):
        yield {"type": "content", "delta": content_text[i : i + 8]}
        await asyncio.sleep(0.02)

    # Synthetic usage
    p = sum(
        len(m.get("content", "")) if isinstance(m.get("content"), str) else 100
        for m in messages
    ) // 3
    c = len(content_text) // 3
    yield {
        "type": "usage",
        "usage": {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c},
    }


# ─────────────────────────── Real backend (LiteLLM) ───────────────────────────


async def _litellm_stream(
    messages: list[dict[str, Any]], model: str
) -> AsyncIterator[dict[str, Any]]:
    try:
        import litellm  # imported lazily to keep test startup fast
    except ImportError as e:
        yield {"type": "error", "message": f"litellm not installed: {e}"}
        return

    api_key = _api_key_for(model)
    api_base = _api_base_for(model)
    timeout = get_settings().LLM_TIMEOUT_SECONDS

    try:
        response = await litellm.acompletion(
            model=_litellm_model_id(model),
            messages=messages,
            stream=True,
            api_key=api_key or None,
            api_base=api_base,
            timeout=timeout,
            stream_options={"include_usage": True},
            **_completion_kwargs(model),
        )
    except Exception as e:  # noqa: BLE001
        logger.exception("litellm.acompletion failed")
        yield {"type": "error", "message": str(e)}
        return

    try:
        async for chunk in response:
            usage = getattr(chunk, "usage", None)
            if usage:
                u = usage.model_dump() if hasattr(usage, "model_dump") else dict(usage)
                yield {
                    "type": "usage",
                    "usage": {
                        "prompt_tokens": u.get("prompt_tokens"),
                        "completion_tokens": u.get("completion_tokens"),
                        "total_tokens": u.get("total_tokens"),
                    },
                }

            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            if delta is None:
                continue

            # DeepSeek V4 streams thinking output as reasoning_content.
            reasoning = (
                getattr(delta, "reasoning_content", None)
                or (delta.get("reasoning_content") if isinstance(delta, dict) else None)
            )
            if reasoning:
                yield {"type": "reasoning", "delta": reasoning}

            # Anthropic thinking (litellm normalizes to "thinking_blocks") — fallback to "thinking"
            thinking = (
                getattr(delta, "thinking", None)
                or (delta.get("thinking") if isinstance(delta, dict) else None)
            )
            if thinking:
                yield {"type": "reasoning", "delta": thinking}

            content = (
                getattr(delta, "content", None)
                or (delta.get("content") if isinstance(delta, dict) else None)
            )
            if content:
                yield {"type": "content", "delta": content}
    except Exception as e:  # noqa: BLE001
        logger.exception("litellm streaming failed mid-stream")
        yield {"type": "error", "message": str(e)}


# ─────────────────────────── Public entrypoint ───────────────────────────


async def stream_chat(
    messages: list[dict[str, Any]], model: str
) -> AsyncIterator[dict[str, Any]]:
    if should_use_mock(model):
        logger.info("llm_service: using mock backend for model=%s", model)
        async for ev in _mock_stream(messages):
            yield ev
    else:
        logger.info("llm_service: using litellm backend for model=%s", model)
        async for ev in _litellm_stream(messages, model):
            yield ev
