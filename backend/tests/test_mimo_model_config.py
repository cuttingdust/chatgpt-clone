from app.core.config import get_settings
from app.services import model_registry
from app.services.llm_service import (
    _api_base_for,
    _api_key_for,
    _litellm_model_id,
    should_use_mock,
)


def test_mimo_uses_its_own_openai_compatible_provider(monkeypatch):
    monkeypatch.setenv("MIMO_API_KEY", "test-mimo-key")
    monkeypatch.setenv("MIMO_BASE_URL", "https://gateway.example/v1")
    monkeypatch.setenv("MIMO_MODEL", "mimo-v2.5")
    monkeypatch.setenv("LLM_MOCK_MODE", "auto")
    get_settings.cache_clear()
    try:
        assert _api_key_for("mimo/mimo-v2.5") == "test-mimo-key"
        assert _api_base_for("mimo/mimo-v2.5") == "https://gateway.example/v1"
        assert _litellm_model_id("mimo/mimo-v2.5") == "openai/mimo-v2.5"
        assert should_use_mock("mimo/mimo-v2.5") is False
    finally:
        get_settings.cache_clear()


def test_mimo_is_registered_as_reasoning_and_vision_model():
    models = {model["id"]: model for model in model_registry.list_models()}
    mimo = models["mimo/mimo-v2.5"]
    assert mimo["provider"] == "mimo"
    assert mimo["supports_reasoning"] is True
    assert mimo["supports_vision"] is True
