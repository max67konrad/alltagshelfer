"""Editorial RSS news preferences and per-user saved articles.

Revision ID: 72ca4d0e19b7
Revises: 6b1d28e90744
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "72ca4d0e19b7"
down_revision: Union[str, Sequence[str], None] = "6b1d28e90744"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "editorial_news_preferences",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("topics", sa.JSON(), nullable=False),
        sa.Column("sources", sa.JSON(), nullable=False),
    )
    op.create_table(
        "editorial_news_states",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("article_id", sa.String(64), primary_key=True),
        sa.Column("saved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("source_id", sa.String(40), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("editorial_news_states")
    op.drop_table("editorial_news_preferences")
