from datetime import date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import TSTZRANGE
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.shared.db import Base

if TYPE_CHECKING:
    from app.project.models import Project


class TimestampRangeType(TypeDecorator):
    impl = String
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(TSTZRANGE())
        return dialect.type_descriptor(String())


class WorkHours(Base):
    __tablename__ = "work_hours"
    __table_args__ = (
        CheckConstraint(
            "work_strategy_type IN ('interval', 'daily_norm')",
            name="ck_work_hours_strategy",
        ),
        CheckConstraint(
            "(work_strategy_type = 'interval' AND work_interval_start IS NOT NULL "
            "AND work_interval_end IS NOT NULL AND work_interval_start <> work_interval_end) "
            "OR (work_strategy_type = 'daily_norm' AND work_daily_norm > 0 "
            "AND work_daily_norm <= 24)",
            name="ck_work_hours_values",
        ),
        Index(
            "uq_work_hours_current_profile",
            "user_id",
            unique=True,
            postgresql_where=text("project_id IS NULL AND is_current"),
            sqlite_where=text("project_id IS NULL AND is_current = 1"),
        ),
        Index(
            "uq_work_hours_current_project",
            "user_id",
            "project_id",
            unique=True,
            postgresql_where=text("project_id IS NOT NULL AND is_current"),
            sqlite_where=text("project_id IS NOT NULL AND is_current = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("project.id", ondelete="RESTRICT"), nullable=True
    )
    work_strategy_type: Mapped[str] = mapped_column(String(20), nullable=False)
    work_interval_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    work_interval_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    work_daily_norm: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supersedes_id: Mapped[int | None] = mapped_column(
        ForeignKey("work_hours.id", ondelete="RESTRICT"), nullable=True
    )
    is_current: Mapped[bool] = mapped_column(nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    project: Mapped["Project | None"] = relationship(
        back_populates="work_hours", lazy="selectin"
    )


class TimeEntry(Base):
    __tablename__ = "time_entry"
    __table_args__ = (
        UniqueConstraint("task_activity_id", name="uq_time_entry_task_activity"),
        CheckConstraint(
            "duration_hours > 0 AND duration_hours <= 24",
            name="ck_time_entry_duration",
        ),
        Index("ix_time_entry_task_started", "tenant_id", "task_id", "started_at"),
        Index("ix_time_entry_user_started", "tenant_id", "user_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("executors.id", ondelete="RESTRICT"), nullable=False
    )
    work_hours_id: Mapped[int] = mapped_column(
        ForeignKey("work_hours.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"), nullable=False)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("project.id"), nullable=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenant.id"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    work_period: Mapped[str] = mapped_column(TimestampRangeType(), nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    task_activity_id: Mapped[int] = mapped_column(
        ForeignKey("task_activity.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class WorkOvertime(Base):
    __tablename__ = "work_overtimes"
    __table_args__ = (
        UniqueConstraint(
            "assignment_id", "work_date", name="uq_work_overtime_assignment_date"
        ),
        UniqueConstraint("notification_id", name="uq_work_overtime_notification"),
        CheckConstraint("planned_hours >= 0", name="ck_work_overtime_planned_nonnegative"),
        CheckConstraint("actual_hours >= 0", name="ck_work_overtime_actual_nonnegative"),
        CheckConstraint("overtime_hours >= 0", name="ck_work_overtime_hours_nonnegative"),
        CheckConstraint("overtime_cost >= 0", name="ck_work_overtime_cost_nonnegative"),
        Index("ix_work_overtime_user_date", "tenant_id", "user_id", "work_date"),
        Index("ix_work_overtime_project_date", "tenant_id", "project_id", "work_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("executors.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("project.id"), nullable=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"), nullable=False)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenant.id"), nullable=False)
    work_hours_id: Mapped[int] = mapped_column(
        ForeignKey("work_hours.id", ondelete="RESTRICT"), nullable=False
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    planned_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    actual_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    overtime_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    overtime_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_actual: Mapped[bool] = mapped_column(nullable=False, default=True)
    notification_id: Mapped[int | None] = mapped_column(
        ForeignKey("notifications.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

