"""Persist the incorrect-estimate marker on tasks."""

import sqlalchemy as sa

from alembic import op

revision = "59cd02ef3401"
down_revision = "48bc91ad2301"
branch_labels = None
depends_on = None


def upgrade():
    """Initialize existing tasks with a valid estimate."""
    op.add_column(
        "task",
        sa.Column(
            "estimation_failed", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )


def downgrade():
    """Remove the task marker while preserving recorded activity."""
    op.drop_column("task", "estimation_failed")
