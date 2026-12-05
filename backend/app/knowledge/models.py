from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base
from app.user.models import User


class Knowledge(Base):
    __tablename__ = "knowledge"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(10000))
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="selectin")
    questions: Mapped[list["KnowledgeQuestion"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="KnowledgeQuestion.id"
    )


class KnowledgeQuestion(Base):
    __tablename__ = "knowledge_question"

    id: Mapped[int] = mapped_column(primary_key=True)
    knowledge_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("task.id", ondelete="SET NULL")
    )
    text: Mapped[str] = mapped_column(String(5000))
    created_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution_reason: Mapped[str | None] = mapped_column(String(5000))
    accepted_answer_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "knowledge_answer.id", use_alter=True, name="fk_knowledge_accepted_answer"
        )
    )
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answers: Mapped[list["KnowledgeAnswer"]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
        foreign_keys="KnowledgeAnswer.question_id",
        order_by="KnowledgeAnswer.id",
    )


class KnowledgeAnswer(Base):
    __tablename__ = "knowledge_answer"

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge_question.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(String(10000))
    created_by: Mapped[int] = mapped_column(ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    is_client: Mapped[bool] = mapped_column(Boolean, default=False)
    client_name: Mapped[str | None] = mapped_column(String(200))
    client_job_title: Mapped[str | None] = mapped_column(String(150))


class TaskKnowledgeNeed(Base):
    __tablename__ = "task_knowledge_need"

    task_id: Mapped[int] = mapped_column(
        ForeignKey("task.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )
    knowledge_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge.id", ondelete="CASCADE"), primary_key=True
    )
    satisfied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class KnowledgeView(Base):
    __tablename__ = "knowledge_view"

    knowledge_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )
    viewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )


class KnowledgeEvent(Base):
    __tablename__ = "knowledge_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    knowledge_id: Mapped[int] = mapped_column(
        ForeignKey("knowledge.id", ondelete="CASCADE"), index=True
    )
    # Persist the recipient separately so notification visibility follows current project access.
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), index=True
    )
    # Keep the event category as text so new notification kinds do not require a schema migration.
    kind: Mapped[str] = mapped_column(String(30))
    actor_name: Mapped[str] = mapped_column(String(200))
    executor_name: Mapped[str | None] = mapped_column(String(200))
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("knowledge_question.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeActivity(Base):
    __tablename__ = "knowledge_activity"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True
    )
    knowledge_id: Mapped[int | None] = mapped_column(
        ForeignKey("knowledge.id", ondelete="SET NULL"), index=True
    )
    knowledge_title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(40))
    actor_name: Mapped[str] = mapped_column(String(200))
    entity_title: Mapped[str | None] = mapped_column(String(5000))
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("knowledge_question.id", ondelete="SET NULL")
    )
    task_id: Mapped[int | None] = mapped_column(ForeignKey("task.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True
    )
