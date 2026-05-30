"""Text embedding for RAG (Phase 3.B.3)."""

from __future__ import annotations

import hashlib
import logging
import math
from typing import Any

from app.core.config import get_settings
from app.db.types import EMBEDDING_DIMENSION

logger = logging.getLogger(__name__)


def should_use_mock_embedding() -> bool:
    settings = get_settings()
    if settings.EMBEDDING_MOCK_MODE == "always":
        return True
    if settings.EMBEDDING_MOCK_MODE == "never":
        return False
    if settings.OPENAI_API_KEY:
        return False
    if settings.DASHSCOPE_API_KEY:
        return False
    return True


def mock_embed_text(text: str, *, dim: int = EMBEDDING_DIMENSION) -> list[float]:
    """Deterministic pseudo-embedding for dev/tests without an API key."""
    seed = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    counter = 0
    while len(values) < dim:
        block = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        counter += 1
        for i in range(0, len(block), 4):
            if len(values) >= dim:
                break
            n = int.from_bytes(block[i : i + 4], "big", signed=False)
            values.append((n / 2**32) * 2 - 1)
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def _resize_embedding(vec: list[float], dim: int) -> list[float]:
    if len(vec) == dim:
        return vec
    if len(vec) > dim:
        return vec[:dim]
    padded = list(vec)
    while len(padded) < dim:
        padded.extend(vec[: min(len(vec), dim - len(padded))])
    return padded[:dim]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts; uses mock vectors when no provider key is configured."""
    if not texts:
        return []

    settings = get_settings()
    dim = settings.EMBEDDING_DIMENSION

    if should_use_mock_embedding():
        return [mock_embed_text(t, dim=dim) for t in texts]

    try:
        import litellm
    except ImportError as e:
        logger.warning("litellm missing, falling back to mock embeddings")
        return [mock_embed_text(t, dim=dim) for t in texts]

    try:
        response: Any = litellm.embedding(
            model=settings.EMBEDDING_MODEL,
            input=texts,
            timeout=settings.EMBEDDING_TIMEOUT_SECONDS,
        )
        data = response.data if hasattr(response, "data") else response["data"]
        vectors: list[list[float]] = []
        for item in data:
            emb = item.embedding if hasattr(item, "embedding") else item["embedding"]
            vectors.append(_resize_embedding(list(emb), dim))
        return vectors
    except Exception:
        logger.exception("embedding provider failed; using mock embeddings")
        return [mock_embed_text(t, dim=dim) for t in texts]


def embed_text(text: str) -> list[float]:
    return embed_texts([text])[0]
