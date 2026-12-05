"""Track completion status for executor knowledge needs and archived entries."""

import sqlalchemy as sa

from alembic import op

revision = "f17bc683dd38"
down_revision = "f17bc683dd37"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add open need and active knowledge defaults to existing records."""
    op.add_column(
        "task_knowledge_need",
        sa.Column("satisfied", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "knowledge",
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    """Remove need status and archive state columns."""
    op.drop_column("task_knowledge_need", "satisfied")
    op.drop_column("knowledge", "is_archived")
