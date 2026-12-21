"""Link daily overtime rows to durable notifications."""

import sqlalchemy as sa

from alembic import op

revision = "f22bc683dd44"
down_revision = "f21bc683dd43"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Link each daily overtime row to one notification and expose a typed view."""
    op.add_column(
        "work_overtimes",
        sa.Column(
            "overtime_cost",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_check_constraint(
        "ck_work_overtime_cost_nonnegative",
        "work_overtimes",
        "overtime_cost >= 0",
    )
    op.add_column(
        "work_overtimes", sa.Column("notification_id", sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        "fk_work_overtimes_notification_id",
        "work_overtimes",
        "notifications",
        ["notification_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_work_overtime_notification", "work_overtimes", ["notification_id"]
    )
    op.execute(
        """
        CREATE VIEW work_overtime_notifications AS
        SELECT n.id AS notification_id, n.owner_id, n.project_id, n.title,
               n.payload, n.status, n.view_at, n.sent_at, n.created_at,
               w.id AS work_overtime_id, w.user_id, w.assignment_id, w.task_id,
               w.work_date, w.planned_hours, w.actual_hours, w.overtime_hours,
               w.overtime_cost, w.is_actual
        FROM notifications AS n
        JOIN work_overtimes AS w ON w.notification_id = n.id
        WHERE n.notification_type = 'work_overtime'
        """
    )


def downgrade() -> None:
    """Remove the overtime notification view and relationship."""
    op.execute("DROP VIEW work_overtime_notifications")
    op.drop_constraint(
        "uq_work_overtime_notification", "work_overtimes", type_="unique"
    )
    op.drop_constraint(
        "fk_work_overtimes_notification_id", "work_overtimes", type_="foreignkey"
    )
    op.drop_column("work_overtimes", "notification_id")
    op.drop_constraint(
        "ck_work_overtime_cost_nonnegative", "work_overtimes", type_="check"
    )
    op.drop_column("work_overtimes", "overtime_cost")
