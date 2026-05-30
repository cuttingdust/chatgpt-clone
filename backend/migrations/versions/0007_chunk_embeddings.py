"""chunk embeddings + pgvector index (Phase 3.B.1)

Revision ID: 0007_chunk_embeddings
Revises: 0006_chat_rag
Create Date: 2026-05-22 14:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "0007_chunk_embeddings"
down_revision = "0006_chat_rag"
branch_labels = None
depends_on = None

EMBED_DIM = 1024


def upgrade() -> None:
    bind = op.get_bind()
    has_vector = bind.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector')"
        )
    ).scalar()

    if has_vector:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.add_column(
            "chunks",
            sa.Column("embedding", Vector(EMBED_DIM), nullable=True),
        )
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw
            ON chunks USING hnsw (embedding vector_cosine_ops)
            WHERE embedding IS NOT NULL
            """
        )
    else:
        # Dev fallback when Postgres image lacks pgvector — keyword retrieval still works.
        op.add_column(
            "chunks",
            sa.Column("embedding", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    has_vector = bind.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector')"
        )
    ).scalar()
    if has_vector:
        op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.drop_column("chunks", "embedding")
