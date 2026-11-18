"""add assistant action logs

Revision ID: f1c8a4d26b90
Revises: e8c42f6d1a90
Create Date: 2026-08-14 12:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f1c8a4d26b90"
down_revision: Union[str, Sequence[str], None] = "e8c42f6d1a90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_action_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("action_index", sa.Integer(), nullable=False),
        sa.Column("action_type", sa.String(length=40), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=True),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result_message", sa.Text(), nullable=False),
        sa.Column("request_text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "request_fingerprint",
            "action_index",
            name="uq_assistant_action_request_index",
        ),
    )
    op.create_index(
        op.f("ix_assistant_action_logs_project_id"),
        "assistant_action_logs",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assistant_action_logs_request_fingerprint"),
        "assistant_action_logs",
        ["request_fingerprint"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assistant_action_logs_action_type"),
        "assistant_action_logs",
        ["action_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assistant_action_logs_status"),
        "assistant_action_logs",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_assistant_action_logs_status"), table_name="assistant_action_logs")
    op.drop_index(op.f("ix_assistant_action_logs_action_type"), table_name="assistant_action_logs")
    op.drop_index(op.f("ix_assistant_action_logs_request_fingerprint"), table_name="assistant_action_logs")
    op.drop_index(op.f("ix_assistant_action_logs_project_id"), table_name="assistant_action_logs")
    op.drop_table("assistant_action_logs")
