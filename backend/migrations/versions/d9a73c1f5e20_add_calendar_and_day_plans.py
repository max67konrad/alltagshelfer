"""add calendar and day plans

Revision ID: d9a73c1f5e20
Revises: c8f41d2a7b65
Create Date: 2026-08-13 12:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d9a73c1f5e20"
down_revision: Union[str, Sequence[str], None] = "c8f41d2a7b65"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "calendar_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("day_start", sa.String(length=5), nullable=False),
        sa.Column("day_end", sa.String(length=5), nullable=False),
        sa.Column("default_focus_minutes", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "day_plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("date_key", sa.String(length=10), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "items",
            sa.JSON(),
            server_default=sa.text("'[]'::json"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("date_key"),
    )
    op.create_index(
        op.f("ix_day_plans_date_key"),
        "day_plans",
        ["date_key"],
        unique=True,
    )

    op.create_table(
        "calendar_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "all_day",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("location", sa.String(length=300), nullable=True),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["project_tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_id"),
    )
    op.create_index(op.f("ix_calendar_events_start_at"), "calendar_events", ["start_at"], unique=False)
    op.create_index(op.f("ix_calendar_events_end_at"), "calendar_events", ["end_at"], unique=False)
    op.create_index(op.f("ix_calendar_events_source"), "calendar_events", ["source"], unique=False)
    op.create_index(op.f("ix_calendar_events_project_id"), "calendar_events", ["project_id"], unique=False)
    op.create_index(op.f("ix_calendar_events_task_id"), "calendar_events", ["task_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_calendar_events_task_id"), table_name="calendar_events")
    op.drop_index(op.f("ix_calendar_events_project_id"), table_name="calendar_events")
    op.drop_index(op.f("ix_calendar_events_source"), table_name="calendar_events")
    op.drop_index(op.f("ix_calendar_events_end_at"), table_name="calendar_events")
    op.drop_index(op.f("ix_calendar_events_start_at"), table_name="calendar_events")
    op.drop_table("calendar_events")
    op.drop_index(op.f("ix_day_plans_date_key"), table_name="day_plans")
    op.drop_table("day_plans")
    op.drop_table("calendar_preferences")
