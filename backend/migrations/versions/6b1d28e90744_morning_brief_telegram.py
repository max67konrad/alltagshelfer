"""Add opt-in per-user Telegram morning brief configuration.

Revision ID: 6b1d28e90744
Revises: 0b7f4d613a52
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "6b1d28e90744"
down_revision: Union[str, Sequence[str], None] = "0b7f4d613a52"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "morning_brief_settings",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("brief_time", sa.String(5), nullable=False, server_default="07:30"),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Europe/Berlin"),
        sa.Column("telegram_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("pairing_hash", sa.String(64), nullable=True),
        sa.Column("pairing_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_claimed_date", sa.String(10), nullable=True),
        sa.Column("last_claim_token", sa.String(40), nullable=True),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("telegram_chat_id", name="uq_morning_brief_telegram_chat_id"),
    )


def downgrade() -> None:
    op.drop_table("morning_brief_settings")
