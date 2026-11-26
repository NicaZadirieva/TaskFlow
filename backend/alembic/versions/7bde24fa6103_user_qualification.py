"""Add optional qualification without changing existing users or rates."""

import sqlalchemy as sa

from alembic import op

revision = "7bde24fa6103"
down_revision = "6ade13fa4512"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add a nullable level; historical users retain unknown qualification."""
    op.add_column("user", sa.Column("qualification_level", sa.Integer(), nullable=True))
    op.create_check_constraint(
        "ck_user_qualification_level", "user", "qualification_level BETWEEN 1 AND 5"
    )


def downgrade() -> None:
    """Remove qualification data when rolling back this feature."""
    op.drop_constraint("ck_user_qualification_level", "user", type_="check")
    op.drop_column("user", "qualification_level")
