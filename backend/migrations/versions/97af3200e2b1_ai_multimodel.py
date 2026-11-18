"""Add per-user AI model choice and prompt-free usage metrics.

Revision ID: 97af3200e2b1
Revises: 72ca4d0e19b7
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "97af3200e2b1"
down_revision: Union[str, Sequence[str], None] = "72ca4d0e19b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_user_settings",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("model_key", sa.String(40), nullable=False, server_default="groq"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_table(
        "ai_request_metrics",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_key", sa.String(40), nullable=False),
        sa.Column("request_kind", sa.String(16), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_microusd", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_ai_request_metrics_user_id", "ai_request_metrics", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_request_metrics_user_id", table_name="ai_request_metrics")
    op.drop_table("ai_request_metrics")
    op.drop_table("ai_user_settings")
