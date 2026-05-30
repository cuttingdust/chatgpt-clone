"""Embedding service tests."""

from app.services.embedding_service import embed_text, mock_embed_text, should_use_mock_embedding


def test_mock_embed_is_deterministic():
    a = mock_embed_text("hello world")
    b = mock_embed_text("hello world")
    assert a == b
    assert len(a) == 1024


def test_embed_text_uses_mock_without_api_key(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MOCK_MODE", "always")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    assert should_use_mock_embedding()
    vec = embed_text("ping")
    assert len(vec) == 1024
