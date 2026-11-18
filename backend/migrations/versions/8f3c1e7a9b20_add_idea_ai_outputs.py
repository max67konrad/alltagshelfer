"""add idea ai outputs

Revision ID: 8f3c1e7a9b20
Revises: d2d94bcb144a
Create Date: 2026-08-12 22:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '8f3c1e7a9b20'
down_revision: Union[str, Sequence[str], None] = 'd2d94bcb144a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'idea_ai_outputs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('idea_id', sa.Integer(), nullable=False),
        sa.Column('mode', sa.String(length=30), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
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
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(
        op.f('ix_idea_ai_outputs_idea_id'),
        'idea_ai_outputs',
        ['idea_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_idea_ai_outputs_mode'),
        'idea_ai_outputs',
        ['mode'],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f('ix_idea_ai_outputs_mode'),
        table_name='idea_ai_outputs',
    )
    op.drop_index(
        op.f('ix_idea_ai_outputs_idea_id'),
        table_name='idea_ai_outputs',
    )
    op.drop_table('idea_ai_outputs')
