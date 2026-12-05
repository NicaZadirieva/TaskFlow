"""Persist a project-wide knowledge activity timeline."""

import sqlalchemy as sa

from alembic import op

revision = "f18bc683dd40"
down_revision = "f18bc683dd39"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Store activity independently from recipient notifications and backfill existing events."""
    op.create_table(
        "knowledge_activity",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("knowledge_id", sa.Integer(), nullable=True),
        sa.Column("knowledge_title", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("actor_name", sa.String(length=200), nullable=False),
        sa.Column("entity_title", sa.String(length=5000), nullable=True),
        sa.Column("question_id", sa.Integer(), nullable=True),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["knowledge_id"], ["knowledge.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["question_id"], ["knowledge_question.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["task.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_knowledge_activity_project_id", "knowledge_activity", ["project_id"])
    op.create_index("ix_knowledge_activity_knowledge_id", "knowledge_activity", ["knowledge_id"])
    op.create_index("ix_knowledge_activity_created_at", "knowledge_activity", ["created_at"])
    op.execute(
        sa.text(
            """
            INSERT INTO knowledge_activity
                (project_id, knowledge_id, knowledge_title, kind, actor_name,
                 question_id, created_at)
            SELECT DISTINCT p.id, e.knowledge_id, k.title, e.kind, e.actor_name,
                   e.question_id, e.created_at
            FROM knowledge_event AS e
            JOIN knowledge AS k ON k.id = e.knowledge_id
            JOIN project AS p ON p.id = k.project_id
            """
        )
    )


def downgrade() -> None:
    """Remove the project activity timeline."""
    op.drop_index("ix_knowledge_activity_created_at", table_name="knowledge_activity")
    op.drop_index("ix_knowledge_activity_knowledge_id", table_name="knowledge_activity")
    op.drop_index("ix_knowledge_activity_project_id", table_name="knowledge_activity")
    op.drop_table("knowledge_activity")
