"""Tests for mock text chunking."""

from app.services.chunk_service import estimate_token_count, mock_chunks_from_bytes, split_text


class TestChunkService:
    def test_split_text_respects_size(self):
        text = "word " * 500
        parts = split_text(text.strip(), chunk_size=100)
        assert len(parts) >= 2
        assert all(len(p) <= 120 for p in parts)

    def test_mock_pdf_placeholders(self):
        pairs = mock_chunks_from_bytes(b"%PDF", "application/pdf", "doc.pdf", 2400)
        assert len(pairs) >= 3
        assert pairs[0][1] is not None

    def test_token_estimate(self):
        assert estimate_token_count("hello world") >= 2
