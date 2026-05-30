"""Qwen-VL vision integration tests."""

import pytest

from app.services import model_registry
from app.services.attachment_service import build_user_llm_content
from app.services.vision_service import is_qwen_vl_model, vision_capable_model_labels


def test_qwen_vl_models_registered():
    ids = {m["id"] for m in model_registry.list_models()}
    assert "dashscope/qwen-vl-max" in ids
    assert "dashscope/qwen2.5-vl-72b-instruct" in ids


def test_qwen_vl_supports_vision():
    assert model_registry.supports_vision("dashscope/qwen-vl-max")
    assert is_qwen_vl_model("dashscope/qwen-vl-max")


def test_vision_capable_labels_include_qwen(monkeypatch):
    monkeypatch.setenv("LLM_MOCK_MODE", "always")
    from app.core.config import get_settings

    get_settings.cache_clear()  # type: ignore[attr-defined]
    labels = vision_capable_model_labels()
    assert any("Qwen" in label for label in labels)


def test_build_user_llm_content_qwen_vl(monkeypatch):
    from app.models.attachment import Attachment, AttachmentStatus

    att = Attachment(
        id="a1",
        user_id="u1",
        filename="chart.png",
        content_type="image/png",
        size_bytes=10,
        object_key="attachments/u1/a1/chart.png",
        status=AttachmentStatus.READY.value,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.storage_service.read_object",
        lambda key: (b"fakepng", "image/png"),
    )
    content = build_user_llm_content("分析这张图表", [att], "dashscope/qwen-vl-max")
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"


@pytest.mark.asyncio
async def test_check_vision_tool_mock(monkeypatch):
    monkeypatch.setenv("LLM_MOCK_MODE", "always")
    from app.core.config import get_settings
    from app.services.vision_service import check_vision_tool

    get_settings.cache_clear()  # type: ignore[attr-defined]
    status, detail = await check_vision_tool()
    assert status == "ok"
    assert "Qwen-VL" in detail
    get_settings.cache_clear()  # type: ignore[attr-defined]
