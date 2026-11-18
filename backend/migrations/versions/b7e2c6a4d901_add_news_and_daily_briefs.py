"""add news and daily briefs

Revision ID: b7e2c6a4d901
Revises: a6d4e8f19c42
Create Date: 2026-08-13 01:35:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "b7e2c6a4d901"
down_revision: Union[str, Sequence[str], None] = "a6d4e8f19c42"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "news_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("topics", sa.JSON(), nullable=False),
        sa.Column("custom_interests", sa.Text(), nullable=True),
        sa.Column("brief_time", sa.String(length=5), nullable=False),
        sa.Column("brief_length", sa.String(length=20), nullable=False),
        sa.Column("telegram_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("last_telegram_brief_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "news_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("overview", sa.Text(), nullable=False),
        sa.Column("categories", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_news_runs_created_at"), "news_runs", ["created_at"], unique=False)
    op.create_table(
        "news_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("news_run_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("headline", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("why_relevant", sa.Text(), nullable=True),
        sa.Column("importance_score", sa.Integer(), nullable=False),
        sa.Column("personal_relevance_score", sa.Integer(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("source_title", sa.String(length=500), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("source_snippet", sa.Text(), nullable=True),
        sa.Column("source_published_at", sa.String(length=100), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["news_run_id"], ["news_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("news_run_id", "category", "importance_score", "personal_relevance_score"):
        op.create_index(op.f(f"ix_news_items_{column}"), "news_items", [column], unique=False)
    op.create_table(
        "daily_briefs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("date_key", sa.String(length=10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("news_run_id", sa.Integer(), nullable=True),
        sa.Column("task_count", sa.Integer(), nullable=False),
        sa.Column("overdue_count", sa.Integer(), nullable=False),
        sa.Column("reminder_count", sa.Integer(), nullable=False),
        sa.Column("inbox_count", sa.Integer(), nullable=False),
        sa.Column("active_project_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["news_run_id"], ["news_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_daily_briefs_date_key"), "daily_briefs", ["date_key"], unique=False)
    op.create_index(op.f("ix_daily_briefs_news_run_id"), "daily_briefs", ["news_run_id"], unique=False)
    op.create_index(op.f("ix_daily_briefs_created_at"), "daily_briefs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_daily_briefs_created_at"), table_name="daily_briefs")
    op.drop_index(op.f("ix_daily_briefs_news_run_id"), table_name="daily_briefs")
    op.drop_index(op.f("ix_daily_briefs_date_key"), table_name="daily_briefs")
    op.drop_table("daily_briefs")
    for column in ("personal_relevance_score", "importance_score", "category", "news_run_id"):
        op.drop_index(op.f(f"ix_news_items_{column}"), table_name="news_items")
    op.drop_table("news_items")
    op.drop_index(op.f("ix_news_runs_created_at"), table_name="news_runs")
    op.drop_table("news_runs")
    op.drop_table("news_preferences")
