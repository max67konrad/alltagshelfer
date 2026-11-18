"""add business assistant

Revision ID: a6d4e8f19c42
Revises: f5a1d7c3b920
Create Date: 2026-08-13 00:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a6d4e8f19c42'
down_revision: Union[str, Sequence[str], None] = 'f5a1d7c3b920'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'business_profiles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('preferred_types', sa.JSON(), nullable=False),
        sa.Column('goals', sa.JSON(), nullable=False),
        sa.Column('budget_max', sa.Integer(), nullable=True),
        sa.Column('hours_per_week', sa.Integer(), nullable=True),
        sa.Column('technical_level', sa.String(length=20), nullable=False),
        sa.Column('market_scope', sa.String(length=20), nullable=False),
        sa.Column('interests', sa.Text(), nullable=True),
        sa.Column('avoid_topics', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'business_radar_runs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('focus', sa.Text(), nullable=True),
        sa.Column('query', sa.Text(), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'business_radar_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('radar_run_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('snippet', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['radar_run_id'], ['business_radar_runs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_business_radar_sources_radar_run_id'), 'business_radar_sources', ['radar_run_id'], unique=False)

    op.create_table(
        'business_opportunities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('tagline', sa.String(length=500), nullable=False),
        sa.Column('problem', sa.Text(), nullable=False),
        sa.Column('solution', sa.Text(), nullable=False),
        sa.Column('target_customer', sa.Text(), nullable=False),
        sa.Column('monetization', sa.Text(), nullable=False),
        sa.Column('differentiation', sa.Text(), nullable=False),
        sa.Column('technical_approach', sa.Text(), nullable=False),
        sa.Column('mvp', sa.Text(), nullable=False),
        sa.Column('validation_steps', sa.Text(), nullable=False),
        sa.Column('strengths', sa.Text(), nullable=False),
        sa.Column('risks', sa.Text(), nullable=False),
        sa.Column('recommendation', sa.String(length=20), nullable=False),
        sa.Column('recommendation_reason', sa.Text(), nullable=False),
        sa.Column('difficulty_score', sa.Integer(), nullable=False),
        sa.Column('effort_score', sa.Integer(), nullable=False),
        sa.Column('start_capital_score', sa.Integer(), nullable=False),
        sa.Column('scalability_score', sa.Integer(), nullable=False),
        sa.Column('market_potential_score', sa.Integer(), nullable=False),
        sa.Column('monetization_score', sa.Integer(), nullable=False),
        sa.Column('competition_score', sa.Integer(), nullable=False),
        sa.Column('automation_score', sa.Integer(), nullable=False),
        sa.Column('time_to_revenue_score', sa.Integer(), nullable=False),
        sa.Column('personal_fit_score', sa.Integer(), nullable=False),
        sa.Column('total_score', sa.Float(), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('evidence_level', sa.String(length=20), nullable=False),
        sa.Column('evidence_summary', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('radar_run_id', sa.Integer(), nullable=True),
        sa.Column('linked_idea_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['linked_idea_id'], ['ideas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['radar_run_id'], ['business_radar_runs.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('linked_idea_id'),
    )
    for column in ('recommendation', 'total_score', 'source', 'status', 'radar_run_id', 'linked_idea_id'):
        op.create_index(op.f(f'ix_business_opportunities_{column}'), 'business_opportunities', [column], unique=False)

    op.create_table(
        'business_ai_outputs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('opportunity_id', sa.Integer(), nullable=False),
        sa.Column('mode', sa.String(length=30), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['opportunity_id'], ['business_opportunities.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_business_ai_outputs_opportunity_id'), 'business_ai_outputs', ['opportunity_id'], unique=False)
    op.create_index(op.f('ix_business_ai_outputs_mode'), 'business_ai_outputs', ['mode'], unique=False)

    op.create_table(
        'business_ai_output_sources',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('output_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('snippet', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['output_id'], ['business_ai_outputs.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_business_ai_output_sources_output_id'), 'business_ai_output_sources', ['output_id'], unique=False)




def downgrade() -> None:
    op.drop_index(op.f('ix_business_ai_output_sources_output_id'), table_name='business_ai_output_sources')
    op.drop_table('business_ai_output_sources')
    op.drop_index(op.f('ix_business_ai_outputs_mode'), table_name='business_ai_outputs')
    op.drop_index(op.f('ix_business_ai_outputs_opportunity_id'), table_name='business_ai_outputs')
    op.drop_table('business_ai_outputs')
    for column in ('linked_idea_id', 'radar_run_id', 'status', 'source', 'total_score', 'recommendation'):
        op.drop_index(op.f(f'ix_business_opportunities_{column}'), table_name='business_opportunities')
    op.drop_table('business_opportunities')
    op.drop_index(op.f('ix_business_radar_sources_radar_run_id'), table_name='business_radar_sources')
    op.drop_table('business_radar_sources')
    op.drop_table('business_radar_runs')
    op.drop_table('business_profiles')
