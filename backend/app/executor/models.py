from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, ClassVar

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base

if TYPE_CHECKING:
    from app.project.models import ProjectExecutorRate
    from app.task.models import Task
    from app.user.models import User


class Executor(Base):
    __tablename__ = "executors"
    __table_args__ = (
        Index("idx_executor_user_active", "user_id", "is_active"),
        ForeignKeyConstraint(
            ["project_executor_id", "user_id", "tenant_id"],
            ["project_executor.id", "project_executor.user_id", "project_executor.tenant_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_executor_rate_id", "user_id", "tenant_id"],
            [
                "project_executor_rate.id",
                "project_executor_rate.user_id",
                "project_executor_rate.tenant_id",
            ],
            ondelete="RESTRICT",
        ),
        Index(
            "uq_executors_active_user_task_role",
            "tenant_id",
            "task_id",
            "user_id",
            "role_in_task",
            unique=True,
            postgresql_where=text("removed = false AND is_active = true"),
            sqlite_where=text("removed = 0 AND is_active = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenant.id"), nullable=False, index=True
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"), nullable=False)
    project_executor_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    project_executor_rate_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    role_in_task: Mapped[str] = mapped_column(  # Не nullable, всегда есть роль
        String(15), nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # учёт часов по конкретному исполнителю у задачи
    hours: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    planned: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)

    # значение для роли текущего исполнителя этой задачи
    hourly_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)

    assigned_by: Mapped[int | None] = mapped_column(
        ForeignKey("user.id"), nullable=True
    )
    assigner: Mapped["User | None"] = relationship(
        foreign_keys=[assigned_by],
    )

    user: Mapped["User"] = relationship(
        back_populates="executors", foreign_keys=[user_id]
    )
    task: Mapped["Task"] = relationship(back_populates="executors")
    project_executor_rate: Mapped["ProjectExecutorRate | None"] = relationship(
        overlaps="user"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Satisfies Ruff, suppresses the known Pylance override false positive
    __mapper_args__: ClassVar[dict[str, Any]] = {"version_id_col": version}  # type: ignore[override]

    # soft-delete / история переназначений
    removed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remove_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reassigned_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    @property
    def effective_work_schedule(self) -> dict:
        """Return the profile default; project overrides are loaded from work_hours."""
        from app.overtime.schema import WorkSchedule

        project = self.task.project if self.task is not None else None
        if project is not None:
            for schedule in project.work_hours:
                if schedule.user_id == self.user_id and schedule.is_current:
                    return {
                        "strategy": schedule.work_strategy_type,
                        "start": (schedule.work_interval_start or WorkSchedule().start).isoformat(),
                        "end": (schedule.work_interval_end or WorkSchedule().end).isoformat(),
                        "daily_hours": str(schedule.work_daily_norm or WorkSchedule().daily_hours),
                        "timezone": schedule.timezone,
                    }
        return getattr(self.user, "work_schedule", None) or WorkSchedule().model_dump(mode="json")

    def __init__(
        self,
        user_id: int,
        task_id: int,
        tenant_id: int,
        role_in_task: str,
        hours: Decimal | None = None,
        planned: Decimal | None = None,
        hourly_rate: int | None = None,
        assigned_by: int | None = None,
        is_active: bool = True,
        removed: bool = False,
        remove_reason: str | None = None,
        reassigned_reason: str | None = None,
        assigned_at: datetime | None = None,
    ) -> None:
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.task_id = task_id
        self.role_in_task = role_in_task
        if assigned_at is not None:
            self.assigned_at = assigned_at
        self.hours = hours
        self.planned = planned
        self.hourly_rate = hourly_rate
        self.assigned_by = assigned_by
        self.is_active = is_active
        self.removed = removed
        self.remove_reason = remove_reason
        self.reassigned_reason = reassigned_reason


class TaskAssignmentHistory(Base):
    __tablename__ = "task_assignment_history"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('assigned', 'removed', 'reassigned')",
            name="ck_task_assignment_history_event_type",
        ),
        Index("ix_task_assignment_history_task_event", "tenant_id", "task_id", "event_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_assignment_id: Mapped[int] = mapped_column(
        ForeignKey("executors.id", ondelete="RESTRICT"), nullable=False
    )
    project_executor_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_executor.id", ondelete="RESTRICT"), nullable=True
    )
    project_executor_rate_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_executor_rate.id", ondelete="RESTRICT"), nullable=True
    )
    executor_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_executor.id"), nullable=True
    )
    project_id: Mapped[int | None] = mapped_column(ForeignKey("project.id"), nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenant.id"), nullable=False)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"), nullable=False)
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    event_by: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(15), nullable=False)
    event_type: Mapped[str] = mapped_column(String(12), nullable=False)
    hourly_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
