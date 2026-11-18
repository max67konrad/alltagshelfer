"""add daily assistant features

Revision ID: f5a1d7c3b920
Revises: e4b8c2d97f31
Create Date: 2026-08-13 00:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f5a1d7c3b920'
down_revision: Union[str, Sequence[str], None] = 'e4b8c2d97f31'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'notes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column(
            'is_pinned',
            sa.Boolean(),
            server_default=sa.text('false'),
            nullable=False,
        ),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            ondelete='SET NULL',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_notes_project_id'),
        'notes',
        ['project_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_notes_is_pinned'),
        'notes',
        ['is_pinned'],
        unique=False,
    )

    op.create_table(
        'project_decisions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('decision', sa.Text(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_project_decisions_project_id'),
        'project_decisions',
        ['project_id'],
        unique=False,
    )

    op.create_table(
        'reminders',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('message', sa.Text(), nullable=True),
        sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('repeat_rule', sa.String(length=20), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('task_id', sa.Integer(), nullable=True),
        sa.Column('project_id', sa.Integer(), nullable=True),
        sa.Column('idea_id', sa.Integer(), nullable=True),
        sa.Column('last_delivered_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['idea_id'],
            ['ideas.id'],
            ondelete='SET NULL',
        ),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            ondelete='SET NULL',
        ),
        sa.ForeignKeyConstraint(
            ['task_id'],
            ['project_tasks.id'],
            ondelete='SET NULL',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_reminders_due_at'),
        'reminders',
        ['due_at'],
        unique=False,
    )
    op.create_index(
        op.f('ix_reminders_status'),
        'reminders',
        ['status'],
        unique=False,
    )
    op.create_index(
        op.f('ix_reminders_task_id'),
        'reminders',
        ['task_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_reminders_project_id'),
        'reminders',
        ['project_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_reminders_idea_id'),
        'reminders',
        ['idea_id'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_reminders_idea_id'),
        table_name='reminders',
    )
    op.drop_index(
        op.f('ix_reminders_project_id'),
        table_name='reminders',
    )
    op.drop_index(
        op.f('ix_reminders_task_id'),
        table_name='reminders',
    )
    op.drop_index(
        op.f('ix_reminders_status'),
        table_name='reminders',
    )
    op.drop_index(
        op.f('ix_reminders_due_at'),
        table_name='reminders',
    )
    op.drop_table('reminders')

    op.drop_index(
        op.f('ix_project_decisions_project_id'),
        table_name='project_decisions',
    )
    op.drop_table('project_decisions')

    op.drop_index(
        op.f('ix_notes_is_pinned'),
        table_name='notes',
    )
    op.drop_index(
        op.f('ix_notes_project_id'),
        table_name='notes',
    )
    op.drop_table('notes')
