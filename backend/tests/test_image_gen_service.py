"""Image generation service unit tests."""

import pytest

from app.core.config import get_settings
from app.services import image_gen_service


def _clear_settings() -> None:
    get_settings.cache_clear()  # type: ignore[attr-defined]


def test_extract_image_prompt_draw(monkeypatch):
    monkeypatch.setenv("IMAGE_GEN_MOCK_MODE", "always")
    _clear_settings()
    prompt = image_gen_service.extract_image_prompt("/draw a cute cat")
    assert prompt == "a cute cat"
    _clear_settings()


def test_extract_image_prompt_chinese(monkeypatch):
    monkeypatch.setenv("IMAGE_GEN_MOCK_MODE", "always")
    _clear_settings()
    prompt = image_gen_service.extract_image_prompt("生成图片：红色苹果")
    assert prompt == "红色苹果"
    _clear_settings()


def test_extract_image_prompt_disabled(monkeypatch):
    monkeypatch.setenv("IMAGE_GEN_ENABLED", "never")
    _clear_settings()
    assert image_gen_service.extract_image_prompt("/draw cat") is None
    _clear_settings()


@pytest.mark.asyncio
async def test_generate_image_mock(monkeypatch):
    monkeypatch.setenv("IMAGE_GEN_MOCK_MODE", "always")
    _clear_settings()
    result = await image_gen_service.generate_image("mock test icon")
    assert result.mock is True
    assert result.prompt == "mock test icon"
    assert result.url.startswith("http") or result.url.startswith("data:image/png")
    _clear_settings()


@pytest.mark.asyncio
async def test_check_image_gen_mock(monkeypatch):
    monkeypatch.setenv("IMAGE_GEN_MOCK_MODE", "always")
    _clear_settings()
    status, detail = await image_gen_service.check_image_gen_tool()
    assert status == "ok"
    assert "mock" in detail
    _clear_settings()
