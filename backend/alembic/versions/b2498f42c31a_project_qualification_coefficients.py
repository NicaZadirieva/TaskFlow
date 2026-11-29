"""Store assignment qualification coefficients on projects."""

import sqlalchemy as sa

from alembic import op

revision = "b2498f42c31a"
down_revision = "7bde24fa6103"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add optional project coefficients."""
    op.add_column("project", sa.Column("qualification_settings", sa.JSON()))


def downgrade() -> None:
    """Remove stored project coefficients."""
    op.drop_column("project", "qualification_settings")
