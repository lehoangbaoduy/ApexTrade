"""widen director_syntheses.stance to fit APPROVE_WITH_CONDITIONS

Revision ID: b1c9d4e7a3f5
Revises: e91b3c4a7d02
Create Date: 2026-08-26 18:00:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b1c9d4e7a3f5'
down_revision: str | None = 'e91b3c4a7d02'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        'director_syntheses', 'stance',
        existing_type=sa.String(length=20),
        type_=sa.String(length=30),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        'director_syntheses', 'stance',
        existing_type=sa.String(length=30),
        type_=sa.String(length=20),
        existing_nullable=False,
    )
