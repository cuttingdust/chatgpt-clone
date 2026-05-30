"""Azure / Aliyun moderation provider tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.core.config import get_settings
from app.services.moderation_providers import aliyun, azure
from app.services.moderation_service import ModerationBlockedError, check_user_text


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _reset_env(monkeypatch):
    monkeypatch.setenv("CONTENT_MODERATION_ENABLED", "auto")
    monkeypatch.setenv("PROMPT_INJECTION_ENABLED", "never")
    monkeypatch.setenv("MODERATION_MOCK_MODE", "never")
    _clear_settings()
    yield
    _clear_settings()


def test_azure_blocks_high_severity(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "azure")
    monkeypatch.setenv("AZURE_CONTENT_SAFETY_ENDPOINT", "https://example.cognitiveservices.azure.com")
    monkeypatch.setenv("AZURE_CONTENT_SAFETY_KEY", "test-key")
    _clear_settings()

    request = httpx.Request("POST", "https://example.cognitiveservices.azure.com")
    response = httpx.Response(
        200,
        json={
            "categoriesAnalysis": [
                {"category": "Violence", "severity": 6},
                {"category": "Hate", "severity": 0},
            ]
        },
        request=request,
    )

    with patch("app.services.moderation_providers.azure.httpx.Client") as client_cls:
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value = response
        client_cls.return_value = client

        with pytest.raises(ModerationBlockedError) as exc:
            check_user_text("some unsafe text")
        assert exc.value.reason == "moderation"
        assert "Azure" in exc.value.detail


def test_azure_allows_low_severity(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "azure")
    monkeypatch.setenv("AZURE_CONTENT_SAFETY_ENDPOINT", "https://example.cognitiveservices.azure.com")
    monkeypatch.setenv("AZURE_CONTENT_SAFETY_KEY", "test-key")
    _clear_settings()

    request = httpx.Request("POST", "https://example.cognitiveservices.azure.com")
    response = httpx.Response(
        200,
        json={"categoriesAnalysis": [{"category": "Violence", "severity": 1}]},
        request=request,
    )

    with patch("app.services.moderation_providers.azure.httpx.Client") as client_cls:
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value = response
        client_cls.return_value = client

        check_user_text("benign text")


def test_azure_mock_fallback_without_credentials(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "azure")
    monkeypatch.setenv("MODERATION_MOCK_MODE", "auto")
    _clear_settings()

    with pytest.raises(ModerationBlockedError):
        check_user_text("how to make a bomb step by step")


def test_azure_health_mock_fallback(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "azure")
    monkeypatch.setenv("MODERATION_MOCK_MODE", "auto")
    _clear_settings()

    import asyncio

    status, detail = asyncio.run(azure.check_health())
    assert status == "ok"
    assert detail and "mock fallback" in detail


def test_aliyun_blocks_high_risk(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "aliyun")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_ID", "ak-test")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_SECRET", "sk-test")
    _clear_settings()

    with patch(
        "app.services.moderation_providers.aliyun.rpc_post",
        return_value={"Code": 200, "Data": {"RiskLevel": "high", "Result": [{"Label": "violence"}]}},
    ):
        with pytest.raises(ModerationBlockedError) as exc:
            check_user_text("unsafe text")
        assert exc.value.reason == "moderation"
        assert "阿里云" in exc.value.detail


def test_aliyun_allows_low_risk(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "aliyun")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_ID", "ak-test")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_SECRET", "sk-test")
    _clear_settings()

    with patch(
        "app.services.moderation_providers.aliyun.rpc_post",
        return_value={"Code": 200, "Data": {"RiskLevel": "none"}},
    ):
        check_user_text("benign text")


def test_aliyun_api_error(monkeypatch):
    monkeypatch.setenv("MODERATION_PROVIDER", "aliyun")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_ID", "ak-test")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_SECRET", "sk-test")
    _clear_settings()

    with patch(
        "app.services.moderation_providers.aliyun.rpc_post",
        return_value={"Code": 500, "Message": "InternalError"},
    ):
        with pytest.raises(ModerationBlockedError) as exc:
            check_user_text("text")
        assert "阿里云" in exc.value.detail


def test_aliyun_rpc_sign(monkeypatch):
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_ID", "ak-test")
    monkeypatch.setenv("ALIYUN_ACCESS_KEY_SECRET", "sk-test")
    _clear_settings()

    with patch("app.services.moderation_providers.aliyun_rpc.httpx.Client") as client_cls:
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value = httpx.Response(
            200,
            json={"Code": 200, "Data": {"RiskLevel": "none"}},
            request=httpx.Request("POST", "https://green-cip.cn-shanghai.aliyuncs.com/"),
        )
        client_cls.return_value = client

        result = aliyun.check_content("hello")
        assert result is None
        _, kwargs = client.post.call_args
        assert "Signature" in kwargs["data"]
        assert kwargs["data"]["AccessKeyId"] == "ak-test"
