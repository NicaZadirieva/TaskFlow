"""Add individual project role rates."""
import sqlalchemy as sa

from alembic import op

revision = "37aa38292145"
down_revision = "2f1a3b4c5d6e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_rate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("project.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("role", sa.String(15), nullable=False),
        sa.Column("hourly_rate", sa.Integer(), nullable=False),
        sa.UniqueConstraint("project_id", "user_id", "role", name="uq_project_rate"),
        sa.CheckConstraint("hourly_rate >= 0", name="ck_project_rate_nonnegative"),
    )


def downgrade() -> None:
    op.drop_table("project_rate")
