"""Document text extraction (Phase 3.B.2)."""

from __future__ import annotations

import io
import logging

from app.services import chunk_service

logger = logging.getLogger(__name__)


def extract_text_segments(
    raw: bytes, content_type: str, filename: str
) -> list[tuple[str, int | None]]:
    """Parse bytes into (text, page_number) segments ready for chunking."""
    ct = (content_type or "").lower()
    name = filename.lower()

    if ct.startswith("text/") or name.endswith((".md", ".markdown", ".txt", ".csv")):
        text = raw.decode("utf-8", errors="replace")
        return [(chunk, None) for chunk in chunk_service.split_text(text)]

    if ct == "application/pdf" or name.endswith(".pdf"):
        return _extract_pdf(raw, filename)

    # Best-effort decode for unknown types
    try:
        text = raw.decode("utf-8", errors="replace").strip()
        if text:
            return [(chunk, None) for chunk in chunk_service.split_text(text)]
    except Exception:
        logger.debug("extract_text_segments: binary fallback for %s", filename)

    return [(f"(无法解析的二进制文件: {filename})", None)]


def _extract_pdf(raw: bytes, filename: str) -> list[tuple[str, int | None]]:
    try:
        from pypdf import PdfReader
    except ImportError:
        logger.warning("pypdf not installed; PDF parsing unavailable")
        return [(f"(PDF「{filename}」: 安装 pypdf 后可解析)", 1)]

    try:
        reader = PdfReader(io.BytesIO(raw))
    except Exception:
        return [(f"(无法解析 PDF「{filename}」)", 1)]

    segments: list[tuple[str, int | None]] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if not page_text:
            continue
        for chunk in chunk_service.split_text(page_text):
            segments.append((chunk, page_idx))

    if segments:
        return segments

    return [(f"(PDF「{filename}」未提取到可索引文本)", 1)]
