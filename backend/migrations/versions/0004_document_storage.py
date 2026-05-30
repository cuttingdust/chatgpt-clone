"""add documents.object_key and documents.chunk_count

Revision ID: 0004_document_storage
Revises: 0003_knowledge
Create Date: 2026-05-22 02:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_document_storage"
down_revision = "0003_knowledge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("object_key", sa.String(length=512), nullable=False, server_default=""),
    )
    op.add_column(
        "documents",
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.alter_column("documents", "object_key", server_default=None)


def downgrade() -> None:
    op.drop_column("documents", "chunk_count")
    op.drop_column("documents", "object_key")
