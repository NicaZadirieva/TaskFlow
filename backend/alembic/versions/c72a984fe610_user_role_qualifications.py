"""Store qualification per working role without guessing historical roles."""

import sqlalchemy as sa

from alembic import op

revision = "c72a984fe610"
down_revision = "d13ca240a001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add role qualifications; preserve legacy levels for manual reconciliation."""
    op.add_column(
        "user",
        sa.Column("qualifications", sa.JSON(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    """Remove role qualifications, leaving the historical scalar untouched."""
    op.drop_column("user", "qualifications")
