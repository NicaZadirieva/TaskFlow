"""Add single-use task invitations."""

import sqlalchemy as sa

from alembic import op

revision = "6ade13fa4512"
down_revision = "59cd02ef3401"
branch_labels = None
depends_on = None


def upgrade():
    """Store only token hashes and scope every invitation to its tenant and task."""
    op.create_table(
        "task_invitation",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("task.id"), nullable=False),
        sa.Column(
            "tenant_id", sa.Integer(), sa.ForeignKey("tenant.id"), nullable=False
        ),
        sa.Column("invited_by", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("role_in_task", sa.String(15), nullable=False),
        sa.Column("planned", sa.Numeric(6, 2), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("task_id", "email"),
    )
    op.create_index("ix_task_invitation_task_id", "task_invitation", ["task_id"])


def downgrade():
    """Remove pending and consumed invitations."""
    op.drop_table("task_invitation")
