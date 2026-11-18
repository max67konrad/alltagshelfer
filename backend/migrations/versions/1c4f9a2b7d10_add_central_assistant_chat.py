"""add central assistant chat

Revision ID: 1c4f9a2b7d10
Revises: 0b9e72d4a1f3
Create Date: 2026-08-16 22:55:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "1c4f9a2b7d10"
down_revision: Union[str, Sequence[str], None] = "0b9e72d4a1f3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("actions", sa.JSON(), nullable=False),
        sa.Column("confirmation", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assistant_messages_user_id"), "assistant_messages", ["user_id"], unique=False)
    op.create_index(op.f("ix_assistant_messages_created_at"), "assistant_messages", ["created_at"], unique=False)

    op.create_table(
        "assistant_pending_actions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("action_type", sa.String(length=40), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_assistant_pending_actions_user_id"), "assistant_pending_actions", ["user_id"], unique=False)
    op.create_index(op.f("ix_assistant_pending_actions_status"), "assistant_pending_actions", ["status"], unique=False)
    op.create_index(op.f("ix_assistant_pending_actions_expires_at"), "assistant_pending_actions", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_assistant_pending_actions_expires_at"), table_name="assistant_pending_actions")
    op.drop_index(op.f("ix_assistant_pending_actions_status"), table_name="assistant_pending_actions")
    op.drop_index(op.f("ix_assistant_pending_actions_user_id"), table_name="assistant_pending_actions")
    op.drop_table("assistant_pending_actions")
    op.drop_index(op.f("ix_assistant_messages_created_at"), table_name="assistant_messages")
    op.drop_index(op.f("ix_assistant_messages_user_id"), table_name="assistant_messages")
    op.drop_table("assistant_messages")
