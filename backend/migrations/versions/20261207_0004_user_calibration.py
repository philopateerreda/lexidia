"""Add approximate CEFR calibration columns to users.

Revision ID: 20261207_0004
Revises: 20261206_0003
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261207_0004"
down_revision: str | None = "20261206_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add approximate CEFR estimate and calibration timestamp to users."""
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("cefr_estimate", sa.String(length=2), nullable=True))
        batch_op.add_column(sa.Column("calibrated_at", sa.DateTime(), nullable=True))
        batch_op.create_check_constraint(
            "ck_user_cefr_estimate",
            "cefr_estimate IS NULL OR cefr_estimate IN ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')",
        )


def downgrade() -> None:
    """Remove P2a user calibration fields without altering prior-phase tables."""
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_constraint("ck_user_cefr_estimate", type_="check")
        batch_op.drop_column("calibrated_at")
        batch_op.drop_column("cefr_estimate")
