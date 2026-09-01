"""index on risk_envelopes.symbol

Revision ID: d2e8a4f19c56
Revises: b1c9d4e7a3f5
Create Date: 2026-08-27 01:00:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd2e8a4f19c56'
down_revision: str | None = 'b1c9d4e7a3f5'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index('ix_risk_envelopes_symbol', 'risk_envelopes', ['symbol'])


def downgrade() -> None:
    op.drop_index('ix_risk_envelopes_symbol', table_name='risk_envelopes')
