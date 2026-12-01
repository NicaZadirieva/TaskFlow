"""Move user qualifications and schedules from JSON to relational columns."""

import sqlalchemy as sa

from alembic import op

revision = "f16bc683dd36"
down_revision = "f15bc683dd35"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Copy existing JSON values before removing the original columns."""
    op.create_table(
        "user_qualification",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(15), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("user_id", "role", name="uq_user_qualification_role"),
        sa.CheckConstraint(
            "level BETWEEN 1 AND 5", name="ck_user_qualification_level_range"
        ),
    )
    op.create_index("ix_user_qualification_user_id", "user_qualification", ["user_id"])
    op.create_table(
        "user_work_schedule",
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("strategy", sa.String(20), nullable=False),
        sa.Column("start", sa.Time(), nullable=False),
        sa.Column("end", sa.Time(), nullable=False),
        sa.Column("daily_hours", sa.Numeric(4, 2), nullable=False),
        sa.CheckConstraint(
            "strategy IN ('interval', 'daily_norm')", name="ck_user_schedule_strategy"
        ),
        sa.CheckConstraint(
            "daily_hours > 0 AND daily_hours <= 24", name="ck_user_schedule_hours"
        ),
        sa.CheckConstraint('"start" <> "end"', name="ck_user_schedule_interval"),
    )
    op.execute("""
        INSERT INTO user_qualification (user_id, role, level, position)
        SELECT u.id, q.value->>'role', (q.value->>'level')::integer, q.ordinality - 1
        FROM "user" u
        CROSS JOIN LATERAL json_array_elements(
            CASE WHEN json_typeof(u.qualifications) = 'array'
                 THEN u.qualifications ELSE '[]'::json END
        ) WITH ORDINALITY AS q(value, ordinality)
    """)
    op.execute("""
        INSERT INTO user_work_schedule (user_id, strategy, "start", "end", daily_hours)
        SELECT id, COALESCE(work_schedule->>'strategy', 'interval'),
               COALESCE(work_schedule->>'start', '09:00')::time,
               COALESCE(work_schedule->>'end', '18:00')::time,
               COALESCE(work_schedule->>'daily_hours', '8')::numeric
        FROM "user"
        WHERE work_schedule IS NOT NULL AND json_typeof(work_schedule) <> 'null'
    """)
    op.drop_column("user", "qualifications")
    op.drop_column("user", "work_schedule")


def downgrade() -> None:
    """Restore JSON representations, preserving qualification order and inheritance."""
    op.add_column(
        "user",
        sa.Column("qualifications", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column("user", sa.Column("work_schedule", sa.JSON(), nullable=True))
    op.execute("""
        UPDATE "user" u SET qualifications = (
            SELECT COALESCE(json_agg(json_build_object('role', q.role, 'level', q.level)
                                    ORDER BY q.position), '[]'::json)
            FROM user_qualification q WHERE q.user_id = u.id
        )
    """)
    op.execute("""
        UPDATE "user" u SET work_schedule = json_build_object(
            'strategy', s.strategy, 'start', s.start, 'end', s.end,
            'daily_hours', s.daily_hours::text
        ) FROM user_work_schedule s WHERE s.user_id = u.id
    """)
    op.drop_table("user_work_schedule")
    op.drop_table("user_qualification")
