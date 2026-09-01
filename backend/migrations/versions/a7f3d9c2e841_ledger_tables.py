"""ledger tables

Revision ID: a7f3d9c2e841
Revises: d2e8a4f19c56
Create Date: 2026-08-27 15:50:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7f3d9c2e841'
down_revision: str | None = 'd2e8a4f19c56'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('ledger_accounts',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('cash', sa.Float(), nullable=False),
    sa.Column('starting_nav', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.CheckConstraint('cash >= 0', name='ck_ledger_accounts_cash_nonnegative'),
    )

    op.create_table('positions',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('instrument_type', sa.String(length=10), nullable=False),
    sa.Column('symbol', sa.String(length=10), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('quantity', sa.Float(), nullable=True),
    sa.Column('avg_cost', sa.Float(), nullable=True),
    sa.Column('realized_pnl', sa.Float(), nullable=True),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('originating_run_id', sa.UUID(), nullable=True),
    sa.Column('originating_recommendation_id', sa.UUID(), nullable=True),
    sa.Column('opened_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['originating_run_id'], ['pipeline_runs.id'], ),
    sa.ForeignKeyConstraint(['originating_recommendation_id'], ['cio_recommendations.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.CheckConstraint("status IN ('OPEN', 'CLOSED')", name='ck_positions_status_known_values'),
    )
    op.create_index('ix_positions_symbol', 'positions', ['symbol'])

    op.create_table('position_legs',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('position_id', sa.UUID(), nullable=False),
    sa.Column('strike', sa.Float(), nullable=False),
    sa.Column('expiration', sa.Date(), nullable=False),
    sa.Column('right', sa.String(length=4), nullable=False),
    sa.Column('contracts', sa.Integer(), nullable=False),
    sa.Column('avg_cost', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['position_id'], ['positions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.CheckConstraint('contracts != 0', name='ck_position_legs_contracts_nonzero'),
    )
    op.create_index('ix_position_legs_position_id', 'position_legs', ['position_id'])

    op.create_table('orders',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('client_order_id', sa.String(length=100), nullable=False),
    sa.Column('instrument_type', sa.String(length=10), nullable=False),
    sa.Column('symbol', sa.String(length=10), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('rejection_reason', sa.String(length=500), nullable=True),
    sa.Column('position_id', sa.UUID(), nullable=True),
    sa.Column('originating_run_id', sa.UUID(), nullable=True),
    sa.Column('originating_recommendation_id', sa.UUID(), nullable=True),
    sa.Column('filled_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['position_id'], ['positions.id'], ),
    sa.ForeignKeyConstraint(['originating_run_id'], ['pipeline_runs.id'], ),
    sa.ForeignKeyConstraint(['originating_recommendation_id'], ['cio_recommendations.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('client_order_id', name='uq_orders_client_order_id'),
    sa.CheckConstraint("status IN ('PENDING', 'FILLED', 'REJECTED')", name='ck_orders_status_known_values'),
    )
    op.create_index('ix_orders_symbol', 'orders', ['symbol'])

    op.create_table('order_legs',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('order_id', sa.UUID(), nullable=False),
    sa.Column('strike', sa.Float(), nullable=False),
    sa.Column('expiration', sa.Date(), nullable=False),
    sa.Column('right', sa.String(length=4), nullable=False),
    sa.Column('contracts', sa.Integer(), nullable=False),
    sa.Column('avg_cost', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], ),
    sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_order_legs_order_id', 'order_legs', ['order_id'])


def downgrade() -> None:
    op.drop_index('ix_order_legs_order_id', table_name='order_legs')
    op.drop_table('order_legs')
    op.drop_index('ix_orders_symbol', table_name='orders')
    op.drop_table('orders')
    op.drop_index('ix_position_legs_position_id', table_name='position_legs')
    op.drop_table('position_legs')
    op.drop_index('ix_positions_symbol', table_name='positions')
    op.drop_table('positions')
    op.drop_table('ledger_accounts')
