"""Add project-level overtime coefficient rule settings."""

import sqlalchemy as sa

from alembic import op

revision = "f24bc683dd46"
down_revision = "f23bc683dd45"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Store the optional overtime coefficient rule on each project."""
    op.add_column(
        "project",
        sa.Column("overtime_rule_settings", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    """Remove the project overtime coefficient rule settings."""
    op.drop_column("project", "overtime_rule_settings")
