"""add projects and research

Revision ID: c7a91f42d6e0
Revises: 8f3c1e7a9b20
Create Date: 2026-08-12 22:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c7a91f42d6e0'
down_revision: Union[str, Sequence[str], None] = '8f3c1e7a9b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'projects',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('goal', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False),
        sa.Column('source_idea_id', sa.Integer(), nullable=True),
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
            ['source_idea_id'],
            ['ideas.id'],
            ondelete='SET NULL',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_projects_source_idea_id'),
        'projects',
        ['source_idea_id'],
        unique=True,
    )
    op.create_index(
        op.f('ix_projects_status'),
        'projects',
        ['status'],
        unique=False,
    )

    op.create_table(
        'project_ideas',
        sa.Column('project_id', sa.Integer(), nullable=False),
        sa.Column('idea_id', sa.Integer(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['idea_id'],
            ['ideas.id'],
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('project_id', 'idea_id'),
    )
    op.create_index(
        op.f('ix_project_ideas_idea_id'),
        'project_ideas',
        ['idea_id'],
        unique=False,
    )

    op.create_table(
        'research_runs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('idea_id', sa.Integer(), nullable=True),
        sa.Column('project_id', sa.Integer(), nullable=True),
        sa.Column('mode', sa.String(length=20), nullable=False),
        sa.Column('query', sa.Text(), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ['idea_id'],
            ['ideas.id'],
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['project_id'],
            ['projects.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_research_runs_idea_id'),
        'research_runs',
        ['idea_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_research_runs_project_id'),
        'research_runs',
        ['project_id'],
        unique=False,
    )

    op.create_table(
        'research_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('research_run_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('snippet', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ['research_run_id'],
            ['research_runs.id'],
            ondelete='CASCADE',
        ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_research_sources_research_run_id'),
        'research_sources',
        ['research_run_id'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_research_sources_research_run_id'),
        table_name='research_sources',
    )
    op.drop_table('research_sources')

    op.drop_index(
        op.f('ix_research_runs_project_id'),
        table_name='research_runs',
    )
    op.drop_index(
        op.f('ix_research_runs_idea_id'),
        table_name='research_runs',
    )
    op.drop_table('research_runs')

    op.drop_index(
        op.f('ix_project_ideas_idea_id'),
        table_name='project_ideas',
    )
    op.drop_table('project_ideas')

    op.drop_index(
        op.f('ix_projects_status'),
        table_name='projects',
    )
    op.drop_index(
        op.f('ix_projects_source_idea_id'),
        table_name='projects',
    )
    op.drop_table('projects')
