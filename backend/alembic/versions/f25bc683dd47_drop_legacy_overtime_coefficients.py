"""Remove legacy per-user and per-role overtime coefficient fields."""

import sqlalchemy as sa

from alembic import op

revision = "f25bc683dd47"
down_revision = "f24bc683dd46"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Drop the old ordinary/extended tariff columns; project rules replace them."""
    op.drop_constraint("ck_user_rate_calculation_type", "user", type_="check")
    op.drop_constraint("ck_user_rate_threshold", "user", type_="check")
    op.drop_constraint("ck_user_rate_coefficients", "user", type_="check")
    for column in (
        "rate_calculation_type",
        "rate_threshold_hours",
        "rate_k1",
        "rate_k2",
    ):
        op.drop_column("user", column)

    op.drop_constraint(
        "ck_project_executor_rate_type", "project_executor_rate", type_="check"
    )
    op.drop_constraint(
        "ck_project_executor_rate_threshold", "project_executor_rate", type_="check"
    )
    op.drop_constraint(
        "ck_project_executor_rate_coefficients",
        "project_executor_rate",
        type_="check",
    )
    for column in (
        "rate_calculation_type",
        "rate_threshold_hours",
        "rate_k1",
        "rate_k2",
    ):
        op.drop_column("project_executor_rate", column)


def downgrade() -> None:
    """Restore the legacy tariff columns with ordinary defaults."""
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
    op.create_check_constraint(
        "ck_user_rate_coefficients", "user", "rate_k1 > 0 AND rate_k2 > 0"
    )

    op.add_column(
        "project_executor_rate",
        sa.Column(
            "rate_calculation_type",
            sa.String(length=12),
            nullable=False,
            server_default="ordinary",
        ),
    )
    op.add_column(
        "project_executor_rate",
        sa.Column(
            "rate_threshold_hours",
            sa.Numeric(precision=8, scale=2),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "project_executor_rate",
        sa.Column(
            "rate_k1",
            sa.Numeric(precision=8, scale=4),
            nullable=False,
            server_default="1",
        ),
    )
    op.add_column(
        "project_executor_rate",
        sa.Column(
            "rate_k2",
            sa.Numeric(precision=8, scale=4),
            nullable=False,
            server_default="1",
        ),
    )
    op.create_check_constraint(
        "ck_project_executor_rate_type",
        "project_executor_rate",
        "rate_calculation_type IN ('ordinary', 'extended')",
    )
    op.create_check_constraint(
        "ck_project_executor_rate_threshold",
        "project_executor_rate",
        "rate_threshold_hours >= 0",
    )
    op.create_check_constraint(
        "ck_project_executor_rate_coefficients",
        "project_executor_rate",
        "rate_k1 > 0 AND rate_k2 > 0",
    )
