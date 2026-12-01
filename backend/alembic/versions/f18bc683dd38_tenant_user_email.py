"""Scope user email uniqueness to a tenant."""

from alembic import op

revision = "f18bc683dd38"
down_revision = "f17bc683dd37"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Allow the same email in different tenants while rejecting local duplicates."""
    with op.batch_alter_table("user") as batch:
        batch.drop_constraint("user_email_key", type_="unique")
        batch.create_unique_constraint("uq_user_tenant_email", ["tenant_id", "email"])


def downgrade() -> None:
    """Restore global uniqueness; fails if cross-tenant duplicate emails remain."""
    with op.batch_alter_table("user") as batch:
        batch.drop_constraint("uq_user_tenant_email", type_="unique")
        batch.create_unique_constraint("user_email_key", ["email"])
