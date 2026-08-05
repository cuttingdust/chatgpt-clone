"""RAG retrieval — hybrid search on Postgres, keyword fallback elsewhere (Phase 3.B.4)."""

from __future__ import annotations

import logging

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.knowledge import Chunk, Document
from app.models.user import User
from app.services import embedding_service, knowledge_service

logger = logging.getLogger(__name__)

SNIPPET_LEN = 320
RRF_K = 60


async def _pgvector_enabled(db: AsyncSession) -> bool:
    try:
        bind = db.get_bind()
        if bind.dialect.name != "postgresql":
            return False
        result = await db.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'vector' LIMIT 1")
        )
        return result.scalar_one_or_none() is not None
    except Exception:
        return False


def _to_citation(
    index: int,
    chunk: Chunk,
    doc: Document,
    kb_id: str,
) -> dict:
    snippet = chunk.content
    if len(snippet) > SNIPPET_LEN:
        snippet = snippet[:SNIPPET_LEN].rstrip() + "…"
    return {
        "index": index,
        "chunk_id": chunk.id,
        "document_id": doc.id,
        "knowledge_base_id": kb_id,
        "page": chunk.page_number,
        "snippet": snippet,
        "document_filename": doc.filename,
    }


async def mock_retrieve_citations(
    db: AsyncSession,
    user: User,
    kb_id: str,
    query: str,
    *,
    limit: int | None = None,
) -> list[dict]:
    """Keyword overlap fallback (SQLite tests / no pgvector)."""
    settings = get_settings()
    limit = limit or settings.RAG_CITATION_LIMIT
    await knowledge_service.get_knowledge_base(db, user, kb_id)

    result = await db.execute(
        select(Chunk, Document)
        .join(Document, Chunk.document_id == Document.id)
        .where(Chunk.knowledge_base_id == kb_id)
        .order_by(Chunk.chunk_index)
    )
    rows = list(result.all())
    if not rows:
        return []

    terms = [t.lower() for t in query.split() if len(t) > 1]
    scored: list[tuple[int, Chunk, Document]] = []
    for chunk, doc in rows:
        text_lower = chunk.content.lower()
        score = sum(1 for term in terms if term in text_lower)
        scored.append((score, chunk, doc))

    scored.sort(key=lambda item: (-item[0], item[1].chunk_index))
    if any(score > 0 for score, _, _ in scored):
        picked = [item for item in scored if item[0] > 0][:limit]
    else:
        picked = scored[:limit]

    return [
        _to_citation(i, chunk, doc, kb_id)
        for i, (_, chunk, doc) in enumerate(picked, start=1)
    ]


async def _hybrid_retrieve_postgres(
    db: AsyncSession,
    kb_id: str,
    query: str,
    *,
    limit: int,
) -> list[tuple[Chunk, Document]]:
    settings = get_settings()
    top_k = max(settings.RAG_TOP_K, limit)
    query_vec = embedding_service.embed_text(query)
    vec_literal = "[" + ",".join(f"{v:.8f}" for v in query_vec) + "]"

    vector_rows = await db.execute(
        text(
            """
            SELECT c.id AS chunk_id
            FROM chunks c
            WHERE c.knowledge_base_id = :kb_id
              AND c.embedding IS NOT NULL
            ORDER BY c.embedding <=> CAST(:query_vec AS vector)
            LIMIT :top_k
            """
        ),
        {"kb_id": kb_id, "query_vec": vec_literal, "top_k": top_k},
    )
    vector_ids = [row.chunk_id for row in vector_rows]

    text_rows = await db.execute(
        text(
            """
            SELECT c.id AS chunk_id
            FROM chunks c
            WHERE c.knowledge_base_id = :kb_id
              AND similarity(c.content, :query) > 0.05
            ORDER BY similarity(c.content, :query) DESC
            LIMIT :top_k
            """
        ),
        {"kb_id": kb_id, "query": query, "top_k": top_k},
    )
    text_ids = [row.chunk_id for row in text_rows]

    ranks: dict[str, float] = {}
    for rank, chunk_id in enumerate(vector_ids):
        ranks[chunk_id] = ranks.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank + 1)
    for rank, chunk_id in enumerate(text_ids):
        ranks[chunk_id] = ranks.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank + 1)

    if not ranks:
        return []

    ordered_ids = sorted(ranks, key=lambda chunk_id: ranks[chunk_id], reverse=True)[:limit]
    result = await db.execute(
        select(Chunk, Document)
        .join(Document, Chunk.document_id == Document.id)
        .where(Chunk.id.in_(ordered_ids))
    )
    by_id = {chunk.id: (chunk, doc) for chunk, doc in result.all()}
    return [by_id[cid] for cid in ordered_ids if cid in by_id]


async def retrieve_citations(
    db: AsyncSession,
    user: User,
    kb_id: str,
    query: str,
    *,
    limit: int | None = None,
) -> list[dict]:
    """Top citations for a query — hybrid on Postgres, keyword fallback otherwise."""
    settings = get_settings()
    limit = limit or settings.RAG_CITATION_LIMIT
    await knowledge_service.get_knowledge_base(db, user, kb_id)

    if await _pgvector_enabled(db):
        try:
            rows = await _hybrid_retrieve_postgres(db, kb_id, query, limit=limit)
            if rows:
                return [
                    _to_citation(i, chunk, doc, kb_id)
                    for i, (chunk, doc) in enumerate(rows, start=1)
                ]
        except Exception:
            logger.exception("hybrid retrieval failed; falling back to keyword search")

    return await mock_retrieve_citations(db, user, kb_id, query, limit=limit)


def inject_rag_context(history: list[dict], citations: list[dict]) -> list[dict]:
    """Prepend/extend system prompt with retrieved excerpts."""
    if not citations:
        return history

    ctx_lines = [
        f"[{c['index']}] ({c.get('document_filename') or 'document'}): {c['snippet']}"
        for c in citations
    ]
    rag_block = (
        "The following excerpts were retrieved from the user's knowledge base. "
        "Use them when answering and refer to them with bracket indices like [1].\n\n"
        + "\n\n".join(ctx_lines)
    )

    history = list(history)
    if history and history[0].get("role") == "system":
        history[0] = {
            "role": "system",
            "content": history[0]["content"] + "\n\n" + rag_block,
        }
    else:
        history.insert(0, {"role": "system", "content": rag_block})
    return history
