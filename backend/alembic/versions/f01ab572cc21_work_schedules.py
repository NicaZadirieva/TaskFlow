"""Add local work schedule defaults and assignment overrides."""

import sqlalchemy as sa

from alembic import op

revision = "f01ab572cc21"
down_revision = "c72a984fe610"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add nullable policies; null uses the specialist's default schedule."""
    op.add_column("user", sa.Column("work_schedule", sa.JSON(), nullable=True))
    op.add_column("executors", sa.Column("work_schedule", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Remove schedule settings without altering logged work."""
    op.drop_column("executors", "work_schedule")
    op.drop_column("user", "work_schedule")
