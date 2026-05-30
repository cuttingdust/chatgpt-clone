"""Document parsing tests."""

from app.services.parse_service import extract_text_segments


def test_extract_plain_text():
    raw = b"# Title\n\nHello RAG world.\n" * 3
    segments = extract_text_segments(raw, "text/plain", "notes.md")
    assert len(segments) >= 1
    assert "RAG" in segments[0][0]


def test_extract_pdf_empty_fallback():
    # Minimal invalid PDF bytes triggers fallback message
    segments = extract_text_segments(b"%PDF-", "application/pdf", "empty.pdf")
    assert len(segments) >= 1
