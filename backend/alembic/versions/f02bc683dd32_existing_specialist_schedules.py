"""Initialize work schedules for existing specialists without overriding their settings."""

from alembic import op

revision = "f02bc683dd32"
down_revision = "f01ab572cc21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Give existing internal users defaults; assignments continue inheriting profiles."""
    op.execute(
        """UPDATE "user"
        SET work_schedule = '{"strategy":"interval","start":"09:00","end":"18:00","daily_hours":"8"}'
        WHERE (work_schedule IS NULL OR CAST(work_schedule AS TEXT) = 'null')
        AND role IN ('OWNER', 'TEAM')"""
    )


def downgrade() -> None:
    """Retain profile settings because defaults cannot be distinguished from user choices."""
