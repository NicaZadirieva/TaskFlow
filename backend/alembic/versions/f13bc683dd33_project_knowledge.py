"""Introduce project knowledge, executor questions and attributed answers."""

import sqlalchemy as sa

from alembic import op

revision = "f13bc683dd33"
down_revision = "f02bc683dd32"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create knowledge tables without modifying existing project data."""
    op.add_column(
        "tenant",
        sa.Column(
            "knowledge_risk_threshold", sa.Integer(), nullable=False, server_default="3"
        ),
    )
    op.create_check_constraint(
        "ck_tenant_knowledge_risk_threshold",
        "tenant",
        "knowledge_risk_threshold >= 1 AND knowledge_risk_threshold <= 200",
    )
    op.create_table(
        "knowledge",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("project.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(10000), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
    )
    op.create_index("ix_knowledge_project_id", "knowledge", ["project_id"])
    op.create_table(
        "knowledge_question",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "knowledge_id",
            sa.Integer(),
            sa.ForeignKey("knowledge.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "task_id", sa.Integer(), sa.ForeignKey("task.id", ondelete="SET NULL")
        ),
        sa.Column("text", sa.String(5000), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("resolution_reason", sa.String(5000)),
        sa.Column("accepted_answer_id", sa.Integer()),
        sa.Column("resolved_by", sa.Integer(), sa.ForeignKey("user.id")),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_knowledge_question_knowledge_id", "knowledge_question", ["knowledge_id"]
    )
    op.create_table(
        "knowledge_answer",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "question_id",
            sa.Integer(),
            sa.ForeignKey("knowledge_question.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.String(10000), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_client", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("client_name", sa.String(200)),
        sa.Column("client_job_title", sa.String(150)),
    )
    op.create_index(
        "ix_knowledge_answer_question_id", "knowledge_answer", ["question_id"]
    )

    op.create_foreign_key(
        "fk_knowledge_accepted_answer",
        "knowledge_question",
        "knowledge_answer",
        ["accepted_answer_id"],
        ["id"],
    )
    op.create_table(
        "task_knowledge_need",
        sa.Column(
            "task_id",
            sa.Integer(),
            sa.ForeignKey("task.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("user.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "knowledge_id",
            sa.Integer(),
            sa.ForeignKey("knowledge.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )


def downgrade() -> None:
    """Remove knowledge data and tables in dependency order."""
    op.drop_constraint(
        "fk_knowledge_accepted_answer", "knowledge_question", type_="foreignkey"
    )
    op.drop_table("task_knowledge_need")
    op.drop_table("knowledge_answer")
    op.drop_table("knowledge_question")
    op.drop_table("knowledge")
    op.drop_constraint("ck_tenant_knowledge_risk_threshold", "tenant", type_="check")
    op.drop_column("tenant", "knowledge_risk_threshold")
