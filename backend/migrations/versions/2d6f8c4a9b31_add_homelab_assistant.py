"""add homelab assistant foundation

Revision ID: 2d6f8c4a9b31
Revises: 1c4f9a2b7d10
Create Date: 2026-08-19 11:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "2d6f8c4a9b31"
down_revision: Union[str, Sequence[str], None] = "1c4f9a2b7d10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "homelab_integrations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("token_id", sa.String(length=320), nullable=False),
        sa.Column("secret_encrypted", sa.Text(), nullable=False),
        sa.Column("verify_ssl", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider"),
    )
    op.create_index(op.f("ix_homelab_integrations_provider"), "homelab_integrations", ["provider"], unique=True)

    op.create_table(
        "homelab_services",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), server_default="4", nullable=False),
        sa.Column("allow_insecure_tls", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("homelab_services")
    op.drop_index(op.f("ix_homelab_integrations_provider"), table_name="homelab_integrations")
    op.drop_table("homelab_integrations")
