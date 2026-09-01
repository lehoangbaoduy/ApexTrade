"""risk tables

Revision ID: e91b3c4a7d02
Revises: c7e2a4f18b90
Create Date: 2026-08-26 17:00:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e91b3c4a7d02'
down_revision: str | None = 'c7e2a4f18b90'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('risk_envelopes',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('run_id', sa.UUID(), nullable=False),
    sa.Column('symbol', sa.String(length=10), nullable=False),
    sa.Column('status', sa.String(length=30), nullable=False),
    sa.Column('max_position_pct_nav', sa.Float(), nullable=True),
    sa.Column('max_loss_pct_nav', sa.Float(), nullable=True),
    sa.Column('max_contracts', sa.Integer(), nullable=True),
    sa.Column('allowed_strategy_classes', sa.JSON(), nullable=False),
    sa.Column('prohibited_actions', sa.JSON(), nullable=False),
    sa.Column('required_exit_conditions', sa.JSON(), nullable=False),
    sa.Column('risk_flags', sa.JSON(), nullable=False),
    sa.Column('dis_before', sa.Float(), nullable=True),
    sa.Column('dis_min_after', sa.Float(), nullable=True),
    sa.Column('var_before_pct_nav', sa.Float(), nullable=True),
    sa.Column('var_max_after_pct_nav', sa.Float(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['run_id'], ['pipeline_runs.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('run_id', name='uq_risk_envelopes_run_id')
    )

    op.create_table('circuit_breaker_events',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('event_type', sa.String(length=20), nullable=False),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('triggered_by_run_id', sa.UUID(), nullable=True),
    sa.Column('cleared_by_user_id', sa.UUID(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['triggered_by_run_id'], ['pipeline_runs.id'], ),
    sa.ForeignKeyConstraint(['cleared_by_user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_circuit_breaker_events_created_at', 'circuit_breaker_events', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_circuit_breaker_events_created_at', table_name='circuit_breaker_events')
    op.drop_table('circuit_breaker_events')
    op.drop_table('risk_envelopes')
