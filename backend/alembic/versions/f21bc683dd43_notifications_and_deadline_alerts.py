"""Add durable notifications and idempotent task deadline alerts."""

import sqlalchemy as sa

from alembic import op

revision = "f21bc683dd43"
down_revision = "f20bc683dd42"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create common owner notifications and task deadline alert lifecycle rows."""
    op.create_unique_constraint("uq_task_id_tenant", "task", ["id", "tenant_id"])
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("notification_type", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="open"),
        sa.Column("view_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("id", "tenant_id", name="uq_notification_id_tenant"),
        sa.ForeignKeyConstraint(["owner_id", "tenant_id"], ["user.id", "user.tenant_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id", "tenant_id"], ["project.id", "project.tenant_id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "ix_notification_owner_created",
        "notifications",
        ["owner_id", sa.text("created_at DESC")],
    )
    op.create_index(
        "ix_notification_queue",
        "notifications",
        ["notification_type", "sent_at", "created_at"],
    )
    op.create_index(
        "ix_notification_owner_view",
        "notifications",
        ["owner_id", "notification_type", "view_at"],
    )
    op.create_index(
        "uq_notification_open_budget_owner_project",
        "notifications",
        ["owner_id", "project_id", "notification_type"],
        unique=True,
        postgresql_where=sa.text("status = 'open' AND notification_type = 'budget_overrun'"),
        sqlite_where=sa.text("status = 'open' AND notification_type = 'budget_overrun'"),
    )
    op.create_table(
        "task_deadline_alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("notification_id", sa.Integer(), nullable=True),
        sa.Column("alert_type", sa.String(length=30), nullable=False),
        sa.Column("old_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recommended_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["task_id", "tenant_id"], ["task.id", "task.tenant_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["notification_id", "tenant_id"], ["notifications.id", "notifications.tenant_id"], ondelete="RESTRICT"),
    )
    op.create_index(
        "uq_task_deadline_alert_open_task_type",
        "task_deadline_alerts",
        ["task_id", "alert_type"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
        sqlite_where=sa.text("status = 'open'"),
    )


def downgrade() -> None:
    """Drop deadline alerts before their common notification table."""
    op.drop_index("uq_task_deadline_alert_open_task_type", table_name="task_deadline_alerts")
    op.drop_table("task_deadline_alerts")
    op.drop_index("uq_notification_open_budget_owner_project", table_name="notifications")
    op.drop_index("ix_notification_owner_view", table_name="notifications")
    op.drop_index("ix_notification_queue", table_name="notifications")
    op.drop_index("ix_notification_owner_created", table_name="notifications")
    op.drop_table("notifications")
    op.drop_constraint("uq_task_id_tenant", "task", type_="unique")
