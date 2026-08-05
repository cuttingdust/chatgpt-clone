from app.core.config import get_settings
from app.services import model_registry
from app.services.llm_service import _completion_kwargs, _litellm_model_id


def test_gateway_model_override(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-v4-flash")
    get_settings.cache_clear()
    try:
        assert _litellm_model_id("deepseek/deepseek-reasoner") == "deepseek/deepseek-v4-flash"
        assert _litellm_model_id("deepseek/deepseek-chat") == "deepseek/deepseek-v4-flash"
        assert _litellm_model_id("deepseek/deepseek-v4-pro") == "deepseek/deepseek-v4-pro"
        ids = {model["id"] for model in model_registry.list_models()}
        assert "deepseek/deepseek-v4-flash" in ids
        assert "deepseek/deepseek-v4-pro" in ids
        assert _completion_kwargs("deepseek/deepseek-v4-pro") == {
            "extra_body": {"thinking": {"type": "enabled"}},
            "reasoning_effort": "high",
        }
    finally:
        get_settings.cache_clear()


def test_thinking_can_be_disabled(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_THINKING_MODE", "disabled")
    get_settings.cache_clear()
    try:
        assert _completion_kwargs("deepseek/deepseek-v4-flash") == {
            "extra_body": {"thinking": {"type": "disabled"}},
        }
    finally:
        get_settings.cache_clear()
