"""Add project roster, role rates and assignment history storage."""

import sqlalchemy as sa

from alembic import op

revision = "f19bc683dd41"
down_revision = "f18bc683dd40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the normalized rate and project executor structures."""
    op.add_column(
        "user",
        sa.Column(
            "rate_calculation_type",
            sa.String(length=12),
            nullable=False,
            server_default="ordinary",
        ),
    )
    op.add_column(
        "user",
        sa.Column(
            "rate_threshold_hours",
            sa.Numeric(precision=8, scale=2),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "user",
        sa.Column(
            "rate_k1",
            sa.Numeric(precision=8, scale=4),
            nullable=False,
            server_default="1",
        ),
    )
    op.add_column(
        "user",
        sa.Column(
            "rate_k2",
            sa.Numeric(precision=8, scale=4),
            nullable=False,
            server_default="1",
        ),
    )
    op.create_check_constraint(
        "ck_user_rate_calculation_type",
        "user",
        "rate_calculation_type IN ('ordinary', 'extended')",
    )
    op.create_check_constraint(
        "ck_user_rate_threshold", "user", "rate_threshold_hours >= 0"
    )
    op.create_check_constraint("ck_user_rate_coefficients", "user", "rate_k1 > 0 AND rate_k2 > 0")

    op.drop_constraint("uq_executors_user_task_role", "executors", type_="unique")
    op.create_index(
        "uq_executors_active_user_task_role",
        "executors",
        ["tenant_id", "task_id", "user_id", "role_in_task"],
        unique=True,
        postgresql_where=sa.text("removed = false AND is_active = true"),
    )

    op.create_table(
        "user_role_rate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=15), nullable=False),
        sa.Column("hourly_rate", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "role", name="uq_user_role_rate_role"),
        sa.CheckConstraint("hourly_rate >= 0", name="ck_user_role_rate_nonnegative"),
    )
    op.create_index("ix_user_role_rate_user_id", "user_role_rate", ["user_id"])
    op.execute(
        sa.text(
            """
            INSERT INTO user_role_rate (user_id, role, hourly_rate)
            SELECT uq.user_id, uq.role, u.hourly_rate
            FROM user_qualification AS uq
            JOIN "user" AS u ON u.id = uq.user_id
            WHERE u.hourly_rate IS NOT NULL AND u.role IN ('OWNER', 'TEAM')
            """
        )
    )

    op.create_unique_constraint("uq_user_id_tenant", "user", ["id", "tenant_id"])
    op.create_unique_constraint("uq_project_id_tenant", "project", ["id", "tenant_id"])

    op.create_table(
        "project_executor",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id", "tenant_id"],
            ["user.id", "user.tenant_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id", "tenant_id"],
            ["project.id", "project.tenant_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("project_id", "user_id", name="uq_project_executor_user"),
        sa.UniqueConstraint(
            "id", "user_id", "tenant_id", name="uq_project_executor_user_tenant"
        ),
    )
    op.create_index("ix_project_executor_tenant_id", "project_executor", ["tenant_id"])
    op.execute(
        sa.text(
            """
            INSERT INTO project_executor (user_id, project_id, tenant_id)
            SELECT DISTINCT source.user_id, source.project_id, source.tenant_id
            FROM (
                SELECT e.user_id, t.project_id, t.tenant_id
                FROM executors AS e
                JOIN task AS t ON t.id = e.task_id
                WHERE t.project_id IS NOT NULL
                UNION
                SELECT pr.user_id, pr.project_id, p.tenant_id
                FROM project_rate AS pr
                JOIN project AS p ON p.id = pr.project_id
            ) AS source
            ON CONFLICT (project_id, user_id) DO NOTHING
            """
        )
    )

    op.create_table(
        "project_executor_rate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_executor_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=15), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("hourly_rate", sa.Integer(), nullable=False),
        sa.Column("rate_calculation_type", sa.String(length=12), nullable=False),
        sa.Column("rate_threshold_hours", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("rate_k1", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("rate_k2", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_executor_id", "user_id", "tenant_id"],
            [
                "project_executor.id",
                "project_executor.user_id",
                "project_executor.tenant_id",
            ],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint(
            "project_executor_id", "role", name="uq_project_executor_rate_role"
        ),
        sa.UniqueConstraint(
            "id", "user_id", "tenant_id", name="uq_project_executor_rate_user_tenant"
        ),
        sa.CheckConstraint("hourly_rate >= 0", name="ck_project_executor_rate_nonnegative"),
        sa.CheckConstraint(
            "rate_calculation_type IN ('ordinary', 'extended')",
            name="ck_project_executor_rate_type",
        ),
        sa.CheckConstraint(
            "rate_threshold_hours >= 0", name="ck_project_executor_rate_threshold"
        ),
        sa.CheckConstraint(
            "rate_k1 > 0 AND rate_k2 > 0", name="ck_project_executor_rate_coefficients"
        ),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO project_executor_rate
                (project_executor_id, role, user_id, tenant_id, hourly_rate,
                 rate_calculation_type, rate_threshold_hours, rate_k1, rate_k2)
            SELECT pe.id, pr.role, pe.user_id, pe.tenant_id, pr.hourly_rate,
                   u.rate_calculation_type, u.rate_threshold_hours, u.rate_k1, u.rate_k2
            FROM project_rate AS pr
            JOIN project_executor AS pe
              ON pe.project_id = pr.project_id AND pe.user_id = pr.user_id
            JOIN "user" AS u ON u.id = pe.user_id
            """
        )
    )

    op.add_column(
        "executors", sa.Column("project_executor_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "executors", sa.Column("project_executor_rate_id", sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        "fk_executors_project_executor_user_tenant",
        "executors",
        "project_executor",
        ["project_executor_id", "user_id", "tenant_id"],
        ["id", "user_id", "tenant_id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_executors_project_executor_rate_user_tenant",
        "executors",
        "project_executor_rate",
        ["project_executor_rate_id", "user_id", "tenant_id"],
        ["id", "user_id", "tenant_id"],
        ondelete="RESTRICT",
    )
    op.execute(
        sa.text(
            """
            UPDATE executors AS e
            SET project_executor_id = pe.id,
                project_executor_rate_id = (
                    SELECT per.id
                    FROM project_executor_rate AS per
                    WHERE per.project_executor_id = pe.id
                      AND per.role = e.role_in_task
                )
            FROM task AS t
            JOIN project_executor AS pe
              ON pe.project_id = t.project_id
            WHERE t.id = e.task_id
              AND pe.user_id = e.user_id
            """
        )
    )

    op.create_table(
        "task_assignment_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_assignment_id", sa.Integer(), nullable=False),
        sa.Column("project_executor_id", sa.Integer(), nullable=True),
        sa.Column("project_executor_rate_id", sa.Integer(), nullable=True),
        sa.Column("executor_id", sa.Integer(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("event_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("event_by", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=15), nullable=False),
        sa.Column("event_type", sa.String(length=12), nullable=False),
        sa.Column("hourly_rate", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["task_assignment_id"], ["executors.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_executor_id"], ["project_executor.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["project_executor_rate_id"],
            ["project_executor_rate.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["executor_id"], ["project_executor.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenant.id"]),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"]),
        sa.ForeignKeyConstraint(["event_by"], ["user.id"]),
        sa.CheckConstraint(
            "event_type IN ('assigned', 'removed', 'reassigned')",
            name="ck_task_assignment_history_event_type",
        ),
    )
    op.create_index(
        "ix_task_assignment_history_task_event",
        "task_assignment_history",
        ["tenant_id", "task_id", "event_at"],
    )
    op.execute(
        sa.text(
            """
            INSERT INTO task_assignment_history
                (task_assignment_id, project_executor_id,
                 project_executor_rate_id, executor_id, project_id,
                 user_id, tenant_id, task_id, event_at, reason, event_by,
                 role, event_type, hourly_rate)
            SELECT e.id, e.project_executor_id, e.project_executor_rate_id,
                   e.project_executor_id, t.project_id, e.user_id, e.tenant_id,
                   e.task_id, e.assigned_at, NULL,
                   COALESCE(e.assigned_by, t.created_by), e.role_in_task,
                   'assigned', e.hourly_rate
            FROM executors AS e
            JOIN task AS t ON t.id = e.task_id
            """
        )
    )
    op.execute(
        """
        CREATE FUNCTION reject_task_assignment_history_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'task_assignment_history is append-only';
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_task_assignment_history_append_only
        BEFORE UPDATE OR DELETE ON task_assignment_history
        FOR EACH ROW EXECUTE FUNCTION reject_task_assignment_history_mutation()
        """
    )
    op.execute(
        """
        CREATE FUNCTION protect_project_executor_rate_history() RETURNS trigger AS $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM executors
                WHERE project_executor_rate_id = OLD.id
            ) THEN
                RAISE EXCEPTION 'project executor rate has assignment history';
            END IF;
            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_project_executor_rate_history
        BEFORE UPDATE OR DELETE ON project_executor_rate
        FOR EACH ROW EXECUTE FUNCTION protect_project_executor_rate_history()
        """
    )


def downgrade() -> None:
    """Remove normalized assignment tables while retaining legacy data."""
    connection = op.get_bind()
    duplicate_history = connection.execute(
        sa.text(
            """
            SELECT 1 FROM executors
            GROUP BY user_id, task_id, role_in_task
            HAVING count(*) > 1
            LIMIT 1
            """
        )
    ).first()
    if duplicate_history is not None:
        raise RuntimeError(
            "Cannot downgrade: repeated assignment history is not representable by the legacy unique constraint"
        )
    op.execute("DROP TRIGGER trg_project_executor_rate_history ON project_executor_rate")
    op.execute("DROP FUNCTION protect_project_executor_rate_history()")
    op.execute("DROP TRIGGER trg_task_assignment_history_append_only ON task_assignment_history")
    op.execute("DROP FUNCTION reject_task_assignment_history_mutation()")
    op.drop_index("ix_task_assignment_history_task_event", table_name="task_assignment_history")
    op.drop_table("task_assignment_history")
    op.drop_index("uq_executors_active_user_task_role", table_name="executors")
    op.create_unique_constraint(
        "uq_executors_user_task_role", "executors", ["user_id", "task_id", "role_in_task"]
    )
    op.drop_constraint(
        "fk_executors_project_executor_rate_user_tenant",
        "executors",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_executors_project_executor_user_tenant",
        "executors",
        type_="foreignkey",
    )
    op.drop_column("executors", "project_executor_rate_id")
    op.drop_column("executors", "project_executor_id")
    op.drop_table("project_executor_rate")
    op.drop_index("ix_project_executor_tenant_id", table_name="project_executor")
    op.drop_table("project_executor")
    op.drop_constraint("uq_project_id_tenant", "project", type_="unique")
    op.drop_constraint("uq_user_id_tenant", "user", type_="unique")
    op.drop_index("ix_user_role_rate_user_id", table_name="user_role_rate")
    op.drop_table("user_role_rate")
    op.drop_constraint("ck_user_rate_coefficients", "user", type_="check")
    op.drop_constraint("ck_user_rate_threshold", "user", type_="check")
    op.drop_constraint("ck_user_rate_calculation_type", "user", type_="check")
    op.drop_column("user", "rate_k2")
    op.drop_column("user", "rate_k1")
    op.drop_column("user", "rate_threshold_hours")
    op.drop_column("user", "rate_calculation_type")
