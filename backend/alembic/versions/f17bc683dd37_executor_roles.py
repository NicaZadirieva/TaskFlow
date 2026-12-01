"""Allow a specialist to hold multiple roles in a task."""

from alembic import op

revision = "f17bc683dd37"
down_revision = "f16bc683dd36"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Make each specialist role a separate assignment."""
    with op.batch_alter_table("executors") as batch:
        batch.drop_constraint("uq_executors_user_task", type_="unique")
        batch.create_unique_constraint(
            "uq_executors_user_task_role", ["user_id", "task_id", "role_in_task"]
        )


def downgrade() -> None:
    """Restore single-role uniqueness; fails if multiple roles still exist."""
    with op.batch_alter_table("executors") as batch:
        batch.drop_constraint("uq_executors_user_task_role", type_="unique")
        batch.create_unique_constraint("uq_executors_user_task", ["user_id", "task_id"])
