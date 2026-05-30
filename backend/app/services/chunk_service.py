"""Mock text chunking for Phase 3.A.3 (real parsing in Phase 3.B.2)."""

from __future__ import annotations

import math
import re

_CHUNK_SIZE = 800
_TOKEN_RE = re.compile(r"\S+")


def estimate_token_count(text: str) -> int:
    tokens = _TOKEN_RE.findall(text)
    return max(1, len(tokens)) if tokens else max(1, len(text) // 4)


def split_text(text: str, chunk_size: int = _CHUNK_SIZE) -> list[str]:
    """Split plain text into fixed-size chunks (mock strategy until Unstructured/MinerU)."""
    cleaned = text.replace("\r\n", "\n").strip()
    if not cleaned:
        return ["(empty document)"]

    parts: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        if end < len(cleaned):
            # Prefer breaking on paragraph or sentence boundary
            break_at = cleaned.rfind("\n\n", start, end)
            if break_at <= start:
                break_at = cleaned.rfind(". ", start, end)
            if break_at > start:
                end = break_at + 1
        piece = cleaned[start:end].strip()
        if piece:
            parts.append(piece)
        start = end if end > start else start + chunk_size

    return parts or ["(empty document)"]


def mock_chunks_from_bytes(
    raw: bytes, content_type: str, filename: str, size_bytes: int
) -> list[tuple[str, int | None]]:
    """Return (content, page_number) pairs for mock ingest."""
    is_text = content_type.startswith("text/") or filename.lower().endswith(
        (".md", ".markdown", ".txt")
    )

    if is_text:
        text = raw.decode("utf-8", errors="replace")
        return [(c, None) for c in split_text(text)]

    # PDF / binary — placeholder chunks until real parser lands
    count = max(3, size_bytes // _CHUNK_SIZE)
    pages = max(1, math.ceil(count / 3))
    chunks: list[tuple[str, int | None]] = []
    for i in range(count):
        page = min(pages, (i * pages) // count + 1)
        chunks.append(
            (
                f"[模拟切片 {i + 1}/{count}] 来自「{filename}」的占位内容。"
                " Phase 3.B 将替换为真实 PDF 解析文本。",
                page,
            )
        )
    return chunks
