"""Hy Token Plan (TokenHub) tests."""

import pytest

from app.core.config import get_settings
from app.services import model_registry
from app.services.hunyuan_token_plan_service import (
    HY_TOKEN_PLAN_MODEL_IDS,
    is_token_plan_api_key,
    is_token_plan_model,
    litellm_model_id,
    token_plan_model_id,
    use_mock_mode,
)
from app.services.llm_service import _api_base_for, _api_key_for, _litellm_model_id, should_use_mock


def _clear() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_MOCK_MODE", "auto")
    monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_ENABLED", "auto")
    monkeypatch.delenv("HUNYUAN_TOKEN_PLAN_API_KEY", raising=False)
    _clear()
    yield
    _clear()


def test_token_plan_model_registered():
    ids = {m["id"] for m in model_registry.list_models()}
    assert "tokenplan/hy3-preview" in ids


def test_token_plan_model_id_mapping():
    assert token_plan_model_id("tokenplan/hy3-preview") == "hy3-preview"
    assert litellm_model_id("tokenplan/hy3-preview") == "openai/hy3-preview"
    assert is_token_plan_model("tokenplan/hy3-preview")


def test_sk_tp_key_detection():
    assert is_token_plan_api_key("sk-tp-abc123")
    assert not is_token_plan_api_key("sk-xxxx")


def test_use_mock_without_key():
    assert use_mock_mode() is True


def test_use_mock_never_with_invalid_key(monkeypatch):
    monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_MOCK_MODE", "never")
    monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_API_KEY", "sk-wrong")
    _clear()
    assert use_mock_mode() is False


def test_llm_service_routes_token_plan(monkeypatch):
    monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_API_KEY", "sk-tp-testkey")
    monkeypatch.setenv("HUNYUAN_TOKEN_PLAN_BASE_URL", "https://api.lkeap.cloud.tencent.com/plan/v3")
    _clear()
    model = "tokenplan/hy3-preview"
    assert _api_key_for(model) == "sk-tp-testkey"
    assert _api_base_for(model) == "https://api.lkeap.cloud.tencent.com/plan/v3"
    assert _litellm_model_id(model) == "openai/hy3-preview"
    assert should_use_mock(model) is False


@pytest.mark.asyncio
async def test_check_token_plan_mock():
    from app.services.hunyuan_token_plan_service import check_token_plan_tool

    status, detail = await check_token_plan_tool()
    assert status == "ok"
    assert "hy3-preview" in detail


def test_hy_model_ids_non_empty():
    assert "hy3-preview" in HY_TOKEN_PLAN_MODEL_IDS
