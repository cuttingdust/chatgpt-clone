"""messages.tool_calls JSON column (Phase 5.C)

Revision ID: 0012_message_tool_calls
Revises: 0011_chat_attachments
Create Date: 2026-05-23 23:00:00.000000
"""

import sqlalchemy as sa
from alembic import op

revision = "0012_message_tool_calls"
down_revision = "0011_chat_attachments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("tool_calls", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "tool_calls")
