"""Join email-scope and knowledge-status migration branches."""

revision = "f18bc683dd39"
down_revision = ("f18bc683dd38", "f17bc683dd38")
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Record that both independent schema changes are present."""


def downgrade() -> None:
    """Split the merged migration heads without reverting either schema change."""
