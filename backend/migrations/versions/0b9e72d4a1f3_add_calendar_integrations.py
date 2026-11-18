"""add calendar integrations

Revision ID: 0b9e72d4a1f3
Revises: f1c8a4d26b90
Create Date: 2026-08-14 16:20:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0b9e72d4a1f3"
down_revision: Union[str, Sequence[str], None] = "f1c8a4d26b90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "calendar_integrations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("server_url", sa.String(length=500), nullable=False),
        sa.Column("username", sa.String(length=320), nullable=False),
        sa.Column("secret_encrypted", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sync_interval_minutes", sa.Integer(), server_default="5", nullable=False),
        sa.Column("lookback_days", sa.Integer(), server_default="30", nullable=False),
        sa.Column("lookahead_days", sa.Integer(), server_default="365", nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_calendar_integrations_provider"), "calendar_integrations", ["provider"], unique=False)

    op.create_table(
        "external_calendars",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("integration_id", sa.Integer(), nullable=False),
        sa.Column("external_url", sa.Text(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("writable", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_default_target", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["integration_id"], ["calendar_integrations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("integration_id", "external_url", name="uq_external_calendar_integration_url"),
    )
    op.create_index(op.f("ix_external_calendars_integration_id"), "external_calendars", ["integration_id"], unique=False)

    op.add_column("calendar_preferences", sa.Column("default_external_calendar_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_calendar_preferences_default_external_calendar_id",
        "calendar_preferences",
        "external_calendars",
        ["default_external_calendar_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_calendar_preferences_default_external_calendar_id"),
        "calendar_preferences",
        ["default_external_calendar_id"],
        unique=False,
    )

    op.add_column("calendar_events", sa.Column("integration_id", sa.Integer(), nullable=True))
    op.add_column("calendar_events", sa.Column("external_calendar_id", sa.Integer(), nullable=True))
    op.add_column("calendar_events", sa.Column("external_href", sa.Text(), nullable=True))
    op.add_column("calendar_events", sa.Column("external_uid", sa.String(length=500), nullable=True))
    op.add_column("calendar_events", sa.Column("external_recurrence_id", sa.String(length=255), nullable=True))
    op.add_column("calendar_events", sa.Column("read_only", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.create_foreign_key(
        "fk_calendar_events_integration_id",
        "calendar_events",
        "calendar_integrations",
        ["integration_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_calendar_events_external_calendar_id",
        "calendar_events",
        "external_calendars",
        ["external_calendar_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_calendar_events_integration_id"), "calendar_events", ["integration_id"], unique=False)
    op.create_index(op.f("ix_calendar_events_external_calendar_id"), "calendar_events", ["external_calendar_id"], unique=False)
    op.create_index(op.f("ix_calendar_events_external_uid"), "calendar_events", ["external_uid"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_calendar_events_external_uid"), table_name="calendar_events")
    op.drop_index(op.f("ix_calendar_events_external_calendar_id"), table_name="calendar_events")
    op.drop_index(op.f("ix_calendar_events_integration_id"), table_name="calendar_events")
    op.drop_constraint("fk_calendar_events_external_calendar_id", "calendar_events", type_="foreignkey")
    op.drop_constraint("fk_calendar_events_integration_id", "calendar_events", type_="foreignkey")
    op.drop_column("calendar_events", "read_only")
    op.drop_column("calendar_events", "external_recurrence_id")
    op.drop_column("calendar_events", "external_uid")
    op.drop_column("calendar_events", "external_href")
    op.drop_column("calendar_events", "external_calendar_id")
    op.drop_column("calendar_events", "integration_id")

    op.drop_index(op.f("ix_calendar_preferences_default_external_calendar_id"), table_name="calendar_preferences")
    op.drop_constraint("fk_calendar_preferences_default_external_calendar_id", "calendar_preferences", type_="foreignkey")
    op.drop_column("calendar_preferences", "default_external_calendar_id")

    op.drop_index(op.f("ix_external_calendars_integration_id"), table_name="external_calendars")
    op.drop_table("external_calendars")
    op.drop_index(op.f("ix_calendar_integrations_provider"), table_name="calendar_integrations")
    op.drop_table("calendar_integrations")
