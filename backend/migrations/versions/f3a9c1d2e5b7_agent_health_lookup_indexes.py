"""agent health lookup indexes

Revision ID: f3a9c1d2e5b7
Revises: a22f28285771
Create Date: 2026-08-26 00:00:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3a9c1d2e5b7'
down_revision: str | None = 'a22f28285771'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index('ix_agent_runs_agent_id', 'agent_runs', ['agent_id'])
    op.create_index('ix_director_syntheses_director_id', 'director_syntheses', ['director_id'])


def downgrade() -> None:
    op.drop_index('ix_director_syntheses_director_id', table_name='director_syntheses')
    op.drop_index('ix_agent_runs_agent_id', table_name='agent_runs')
