"""Persist knowledge event notifications for owners and executors."""

import sqlalchemy as sa

from alembic import op

revision = "f15bc683dd35"
down_revision = "f14bc683dd34"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create durable per-recipient knowledge events."""
    op.create_table(
        "knowledge_event",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "knowledge_id",
            sa.Integer(),
            sa.ForeignKey("knowledge.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recipient_id",
            sa.Integer(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("actor_name", sa.String(200), nullable=False),
        sa.Column("executor_name", sa.String(200)),
        sa.Column(
            "question_id",
            sa.Integer(),
            sa.ForeignKey("knowledge_question.id", ondelete="SET NULL"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_knowledge_event_knowledge_id", "knowledge_event", ["knowledge_id"]
    )
    op.create_index(
        "ix_knowledge_event_recipient_id", "knowledge_event", ["recipient_id"]
    )


def downgrade() -> None:
    """Remove persisted knowledge event notifications."""
    op.drop_table("knowledge_event")
