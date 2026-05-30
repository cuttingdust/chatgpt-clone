"""conversation knowledge_base_id + message citations (Phase 3.A.4)

Revision ID: 0006_chat_rag
Revises: 0005_chunks
Create Date: 2026-05-22 12:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_chat_rag"
down_revision = "0005_chunks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column(
            "knowledge_base_id",
            sa.String(length=36),
            sa.ForeignKey("knowledge_bases.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_conversations_knowledge_base_id",
        "conversations",
        ["knowledge_base_id"],
    )

    op.add_column(
        "messages",
        sa.Column("citations", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("messages", "citations")
    op.drop_index("ix_conversations_knowledge_base_id", table_name="conversations")
    op.drop_column("conversations", "knowledge_base_id")
