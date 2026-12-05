from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, ClassVar

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base

if TYPE_CHECKING:
    from app.task.models import Task
    from app.user.models import User


class Executor(Base):
    __tablename__ = "executors"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "task_id", "role_in_task", name="uq_executors_user_task_role"
        ),
        Index("idx_executor_user_active", "user_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenant.id"), nullable=False, index=True
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"), nullable=False)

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
    # TODO: посмотреть как вычисляется. Можно ли улучшить производительность
    work_schedule: Mapped[dict | None] = mapped_column(JSON, nullable=True)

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
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # TODO(docs): проконсультироваться зачем и описать в комменты
    # Satisfies Ruff, suppresses the known Pylance override false positive
    __mapper_args__: ClassVar[dict[str, Any]] = {"version_id_col": version}  # type: ignore[override]

    # soft-delete / история переназначений
    removed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remove_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reassigned_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    @property
    def effective_work_schedule(self) -> dict:
        """Resolve an assignment override before the specialist's profile default."""
        from app.overtime.schema import WorkSchedule

        return (
            # расписание конкретного исполнителя
            self.work_schedule
            # расписание пользователя, который является исполнителем
            or getattr(self.user, "work_schedule", None)
            # по умолчанию
            or WorkSchedule().model_dump(mode="json")
        )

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
