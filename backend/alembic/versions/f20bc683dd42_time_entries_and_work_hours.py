"""Add versioned work schedules, normalized time entries and daily overtime."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "f20bc683dd42"
down_revision = "f19bc683dd41"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Store schedule versions and enforce non-overlapping user time entries."""
    op.add_column(
        "user_work_schedule",
        sa.Column("timezone", sa.String(length=64), nullable=True),
    )
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "work_hours",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("work_strategy_type", sa.String(length=20), nullable=False),
        sa.Column("work_interval_start", sa.Time(), nullable=True),
        sa.Column("work_interval_end", sa.Time(), nullable=True),
        sa.Column("work_daily_norm", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supersedes_id", sa.Integer(), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supersedes_id"], ["work_hours.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "work_strategy_type IN ('interval', 'daily_norm')",
            name="ck_work_hours_strategy",
        ),
        sa.CheckConstraint(
            "(work_strategy_type = 'interval' AND work_interval_start IS NOT NULL "
            "AND work_interval_end IS NOT NULL AND work_interval_start <> work_interval_end) "
            "OR (work_strategy_type = 'daily_norm' AND work_daily_norm > 0 "
            "AND work_daily_norm <= 24)",
            name="ck_work_hours_values",
        ),
    )
    op.create_index(
        "uq_work_hours_current_profile",
        "work_hours",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("project_id IS NULL AND is_current"),
    )
    op.create_index(
        "uq_work_hours_current_project",
        "work_hours",
        ["user_id", "project_id"],
        unique=True,
        postgresql_where=sa.text("project_id IS NOT NULL AND is_current"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO work_hours
                (user_id, project_id, work_strategy_type, work_interval_start,
                 work_interval_end, work_daily_norm, timezone, version, is_current)
            SELECT u.id, NULL, COALESCE(s.strategy, 'interval'),
                   COALESCE(s."start", time '09:00'),
                   COALESCE(s."end", time '18:00'),
                   COALESCE(s.daily_hours, 8), NULL, 1, TRUE
            FROM "user" AS u
            LEFT JOIN user_work_schedule AS s ON s.user_id = u.id
            WHERE u.role IN ('OWNER', 'TEAM')
            """
        )
    )
    op.drop_column("executors", "work_schedule")

    op.create_table(
        "time_entry",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("work_hours_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_hours", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("work_period", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("task_activity_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["assignment_id"], ["executors.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["work_hours_id"], ["work_hours.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["user.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_activity_id"], ["task_activity.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "duration_hours > 0 AND duration_hours <= 24",
            name="ck_time_entry_duration",
        ),
        sa.UniqueConstraint("task_activity_id", name="uq_time_entry_task_activity"),
        sa.CheckConstraint(
            "lower(work_period) = started_at AND upper(work_period) = ended_at "
            "AND ended_at = started_at + (duration_hours::double precision * interval '1 hour') "
            "AND lower_inc(work_period) AND NOT upper_inc(work_period)",
            name="ck_time_entry_period_matches_duration",
        ),
        postgresql.ExcludeConstraint(
            ("user_id", "="),
            ("work_period", "&&"),
            using="gist",
            name="ex_time_entry_user_no_overlap",
        ),
    )
    op.create_index(
        "ix_time_entry_task_started", "time_entry", ["tenant_id", "task_id", "started_at"]
    )
    op.create_index(
        "ix_time_entry_user_started", "time_entry", ["tenant_id", "user_id", "started_at"]
    )

    op.create_table(
        "work_overtimes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("work_hours_id", sa.Integer(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("planned_hours", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("actual_hours", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("overtime_hours", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("is_actual", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["assignment_id"], ["executors.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["work_hours_id"], ["work_hours.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "assignment_id", "work_date", name="uq_work_overtime_assignment_date"
        ),
        sa.CheckConstraint(
            "planned_hours >= 0", name="ck_work_overtime_planned_nonnegative"
        ),
        sa.CheckConstraint(
            "actual_hours >= 0", name="ck_work_overtime_actual_nonnegative"
        ),
        sa.CheckConstraint(
            "overtime_hours >= 0", name="ck_work_overtime_hours_nonnegative"
        ),
    )
    op.create_index(
        "ix_work_overtime_user_date",
        "work_overtimes",
        ["tenant_id", "user_id", "work_date"],
    )
    op.create_index(
        "ix_work_overtime_project_date",
        "work_overtimes",
        ["tenant_id", "project_id", "work_date"],
    )


def downgrade() -> None:
    """Drop normalized time tables and the timezone placeholder column."""
    op.drop_index("ix_work_overtime_project_date", table_name="work_overtimes")
    op.drop_index("ix_work_overtime_user_date", table_name="work_overtimes")
    op.drop_table("work_overtimes")
    op.add_column(
        "executors", sa.Column("work_schedule", sa.JSON(), nullable=True)
    )
    op.drop_index("ix_time_entry_user_started", table_name="time_entry")
    op.drop_index("ix_time_entry_task_started", table_name="time_entry")
    op.drop_table("time_entry")
    op.drop_index("uq_work_hours_current_project", table_name="work_hours")
    op.drop_index("uq_work_hours_current_profile", table_name="work_hours")
    op.drop_table("work_hours")
    op.drop_column("user_work_schedule", "timezone")
