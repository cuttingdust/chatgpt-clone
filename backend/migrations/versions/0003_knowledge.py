"""knowledge_bases + documents (metadata skeleton for Phase 3)

Revision ID: 0003_knowledge
Revises: 0002_user_avatar
Create Date: 2026-05-22 01:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_knowledge"
down_revision = "0002_user_avatar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    kb_status = postgresql.ENUM(
        "ready", "processing", "empty", name="knowledge_base_status", create_type=True
    )
    doc_status = postgresql.ENUM(
        "pending", "processing", "ready", "error", name="document_status", create_type=True
    )
    bind = op.get_bind()
    kb_status.create(bind, checkfirst=True)
    doc_status.create(bind, checkfirst=True)

    op.create_table(
        "knowledge_bases",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("document_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "status",
            postgresql.ENUM(name="knowledge_base_status", create_type=False),
            nullable=False,
            server_default="empty",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "knowledge_base_id",
            sa.String(length=36),
            sa.ForeignKey("knowledge_bases.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(name="document_status", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("documents")
    op.drop_table("knowledge_bases")
    bind = op.get_bind()
    postgresql.ENUM(name="document_status", create_type=False).drop(bind, checkfirst=True)
    postgresql.ENUM(name="knowledge_base_status", create_type=False).drop(bind, checkfirst=True)
