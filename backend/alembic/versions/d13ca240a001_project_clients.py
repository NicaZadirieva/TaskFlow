"""Support multiple clients with equal access and different importance."""

import sqlalchemy as sa

from alembic import op

revision = "d13ca240a001"
down_revision = "b2498f42c31a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Preserve existing clients as primary memberships."""
    op.create_table(
        "project_client",
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("importance", sa.String(9), nullable=False),
        sa.Column("job_title", sa.String(150)),
        sa.Column("contact_topics", sa.String(2000)),
        sa.Column("phone", sa.String(100)),
        sa.Column("contact_time", sa.String(250)),
        sa.CheckConstraint(
            "importance IN ('primary', 'secondary')",
            name="ck_project_client_importance",
        ),
    )
    op.execute(
        "INSERT INTO project_client (project_id, user_id, importance) SELECT id, client_id, 'primary' FROM project WHERE client_id IS NOT NULL"
    )


def downgrade() -> None:
    """Retain one primary client where the legacy column is empty."""
    op.execute(
        "UPDATE project SET client_id = (SELECT MIN(user_id) FROM project_client WHERE project_id = project.id AND importance = 'primary') WHERE client_id IS NULL"
    )
    op.drop_table("project_client")
