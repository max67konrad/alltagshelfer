"""add richer news content

Revision ID: c8f41d2a7b65
Revises: b7e2c6a4d901
Create Date: 2026-08-13 02:05:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c8f41d2a7b65"
down_revision: Union[str, Sequence[str], None] = "b7e2c6a4d901"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "news_items",
        sa.Column(
            "bullet_points",
            sa.JSON(),
            server_default=sa.text("'[]'::json"),
            nullable=False,
        ),
    )
    op.add_column(
        "news_items",
        sa.Column("detail_summary", sa.Text(), nullable=True),
    )
    op.execute(
        "UPDATE news_items SET detail_summary = summary "
        "WHERE detail_summary IS NULL"
    )


def downgrade() -> None:
    op.drop_column("news_items", "detail_summary")
    op.drop_column("news_items", "bullet_points")
