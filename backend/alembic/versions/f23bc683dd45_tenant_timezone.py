"""Add a default timezone to each tenant."""

import sqlalchemy as sa

from alembic import op

revision = "f23bc683dd45"
down_revision = "fb7509007ecd"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Set Moscow as the default timezone for existing and new tenants."""
    op.add_column(
        "tenant",
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=False,
            server_default="Europe/Moscow",
        ),
    )


def downgrade() -> None:
    """Remove tenant timezone configuration."""
    op.drop_column("tenant", "timezone")
