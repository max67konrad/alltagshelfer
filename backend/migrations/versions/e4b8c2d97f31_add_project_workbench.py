"""add project workbench

Revision ID: e4b8c2d97f31
Revises: c7a91f42d6e0
Create Date: 2026-08-12 23:27:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e4b8c2d97f31'
down_revision: Union[str, Sequence[str], None] = 'c7a91f42d6e0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'project_milestones',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('target_date', sa.DateTime(timezone=True), nullable=True),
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
        op.f('ix_project_milestones_project_id'),
        'project_milestones',
        ['project_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_project_milestones_status'),
        'project_milestones',
        ['status'],
        unique=False,
    )

    op.create_table(
        'project_messages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column(
            'created_at',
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
        op.f('ix_project_messages_project_id'),
        'project_messages',
        ['project_id'],
        unique=False,
    )

    op.create_table(
        'project_tasks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('milestone_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=300), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('priority', sa.String(length=20), nullable=False),
        sa.Column('due_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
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
            ['milestone_id'],
            ['project_milestones.id'],
            ondelete='SET NULL',
        ),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_project_tasks_milestone_id'),
        'project_tasks',
        ['milestone_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_project_tasks_priority'),
        'project_tasks',
        ['priority'],
        unique=False,
    )
    op.create_index(
        op.f('ix_project_tasks_project_id'),
        'project_tasks',
        ['project_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_project_tasks_status'),
        'project_tasks',
        ['status'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_project_tasks_status'),
        table_name='project_tasks',
    )
    op.drop_index(
        op.f('ix_project_tasks_project_id'),
        table_name='project_tasks',
    )
    op.drop_index(
        op.f('ix_project_tasks_priority'),
        table_name='project_tasks',
    )
    op.drop_index(
        op.f('ix_project_tasks_milestone_id'),
        table_name='project_tasks',
    )
    op.drop_table('project_tasks')

    op.drop_index(
        op.f('ix_project_messages_project_id'),
        table_name='project_messages',
    )
    op.drop_table('project_messages')

    op.drop_index(
        op.f('ix_project_milestones_status'),
        table_name='project_milestones',
    )
    op.drop_index(
        op.f('ix_project_milestones_project_id'),
        table_name='project_milestones',
    )
    op.drop_table('project_milestones')
