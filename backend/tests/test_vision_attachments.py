"""Vision / multimodal attachment helpers."""


from app.models.attachment import Attachment, AttachmentStatus
from app.services.attachment_service import (
    build_user_llm_content,
    image_to_data_url,
    is_image_content_type,
)


def test_is_image_content_type():
    assert is_image_content_type("image/png")
    assert not is_image_content_type("text/plain")


def test_image_to_data_url():
    url = image_to_data_url(b"\x89PNG", "image/png")
    assert url.startswith("data:image/png;base64,")


def test_build_user_llm_content_vision_model(monkeypatch):
    att = Attachment(
        id="a1",
        user_id="u1",
        filename="pic.png",
        content_type="image/png",
        size_bytes=10,
        object_key="attachments/u1/a1/pic.png",
        status=AttachmentStatus.READY.value,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.storage_service.read_object",
        lambda key: (b"fakepng", "image/png"),
    )
    content = build_user_llm_content("描述这张图", [att], "openai/gpt-4o")
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"


def test_build_user_llm_content_mimo_vision_model(monkeypatch):
    att = Attachment(
        id="a1",
        user_id="u1",
        filename="pic.png",
        content_type="image/png",
        size_bytes=10,
        object_key="attachments/u1/a1/pic.png",
        status=AttachmentStatus.READY.value,
    )
    monkeypatch.setattr(
        "app.services.attachment_service.storage_service.read_object",
        lambda key: (b"fakepng", "image/png"),
    )
    content = build_user_llm_content("描述这张图", [att], "mimo/mimo-v2.5")
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"


def test_build_user_llm_content_non_vision_hint():
    att = Attachment(
        id="a1",
        user_id="u1",
        filename="pic.png",
        content_type="image/png",
        size_bytes=10,
        object_key="attachments/u1/a1/pic.png",
        status=AttachmentStatus.READY.value,
    )
    content = build_user_llm_content("", [att], "deepseek/deepseek-v4-flash")
    assert isinstance(content, str)
    assert "不支持 Vision" in content
