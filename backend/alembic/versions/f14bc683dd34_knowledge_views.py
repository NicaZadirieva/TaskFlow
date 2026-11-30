"""Track knowledge views per participant."""

import sqlalchemy as sa

from alembic import op

revision = "f14bc683dd34"
down_revision = "f13bc683dd33"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create persistent per-user knowledge view markers."""
    op.create_table(
        "knowledge_view",
        sa.Column(
            "knowledge_id",
            sa.Integer(),
            sa.ForeignKey("knowledge.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("viewed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    """Remove knowledge view markers."""
    op.drop_table("knowledge_view")
