"""run_id lookup indexes on agent_runs / director_syntheses

Revision ID: c7e2a4f18b90
Revises: f3a9c1d2e5b7
Create Date: 2026-08-26 03:00:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7e2a4f18b90'
down_revision: str | None = 'f3a9c1d2e5b7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index('ix_agent_runs_run_id', 'agent_runs', ['run_id'])
    op.create_index('ix_director_syntheses_run_id', 'director_syntheses', ['run_id'])


def downgrade() -> None:
    op.drop_index('ix_director_syntheses_run_id', table_name='director_syntheses')
    op.drop_index('ix_agent_runs_run_id', table_name='agent_runs')
