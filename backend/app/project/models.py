from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base

if TYPE_CHECKING:
    from app.overtime.models import WorkHours
    from app.user.models import User


class Project(Base):
    __tablename__ = "project"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_project_id_tenant"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenant.id"), nullable=False, index=True
    )
    client_id: Mapped[int | None] = mapped_column(
        ForeignKey("user.id", ondelete="SET NULL"), nullable=True, index=True
    )

    legacy_client: Mapped["User | None"] = relationship(
        foreign_keys=[client_id], lazy="selectin"
    )  # type: ignore

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    budget_hours: Mapped[float | None] = mapped_column(
        Numeric(10, 2), nullable=True
    )  # бюджет в часах
    budget: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    qualification_settings: Mapped[dict | None] = mapped_column(
        JSON(none_as_null=True), nullable=True
    )

    tenant: Mapped["Tenant"] = relationship(back_populates="projects")  # type: ignore  # noqa: F821
    clients: Mapped[list["ProjectClient"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    tasks: Mapped[list["Task"]] = relationship(  # type: ignore  # noqa: F821
        back_populates="project", cascade="all, delete-orphan"
    )
    work_hours: Mapped[list["WorkHours"]] = relationship(
        back_populates="project", lazy="selectin"
    )  # type: ignore[name-defined]


class ProjectRate(Base):
    __tablename__ = "project_rate"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", "role", name="uq_project_rate"),
        CheckConstraint("hourly_rate >= 0", name="ck_project_rate_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(15), nullable=False)
    hourly_rate: Mapped[int] = mapped_column(Integer, nullable=False)


class ProjectExecutor(Base):
    __tablename__ = "project_executor"
    __table_args__ = (
        Index("ix_project_executor_tenant_id", "tenant_id"),
        UniqueConstraint("project_id", "user_id", name="uq_project_executor_user"),
        UniqueConstraint(
            "id", "user_id", "tenant_id", name="uq_project_executor_user_tenant"
        ),
        ForeignKeyConstraint(
            ["user_id", "tenant_id"],
            ["user.id", "user.tenant_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "tenant_id"],
            ["project.id", "project.tenant_id"],
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    project_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenant.id"), nullable=False)
    user: Mapped["User"] = relationship(lazy="selectin")
    rates: Mapped[list["ProjectExecutorRate"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class ProjectExecutorRate(Base):
    __tablename__ = "project_executor_rate"
    __table_args__ = (
        UniqueConstraint(
            "project_executor_id", "role", name="uq_project_executor_rate_role"
        ),
        ForeignKeyConstraint(
            ["project_executor_id", "user_id", "tenant_id"],
            ["project_executor.id", "project_executor.user_id", "project_executor.tenant_id"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "id", "user_id", "tenant_id", name="uq_project_executor_rate_user_tenant"
        ),
        CheckConstraint("hourly_rate >= 0", name="ck_project_executor_rate_nonnegative"),
        CheckConstraint(
            "rate_calculation_type IN ('ordinary', 'extended')",
            name="ck_project_executor_rate_type",
        ),
        CheckConstraint("rate_threshold_hours >= 0", name="ck_project_executor_rate_threshold"),
        CheckConstraint("rate_k1 > 0 AND rate_k2 > 0", name="ck_project_executor_rate_coefficients"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_executor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(15), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenant.id"), nullable=False)
    hourly_rate: Mapped[int] = mapped_column(Integer, nullable=False)
    rate_calculation_type: Mapped[str] = mapped_column(String(12), nullable=False)
    rate_threshold_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    rate_k1: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    rate_k2: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)


class ProjectClient(Base):
    __tablename__ = "project_client"
    __table_args__ = (
        CheckConstraint(
            "importance IN ('primary', 'secondary')",
            name="ck_project_client_importance",
        ),
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )
    importance: Mapped[str] = mapped_column(String(9), nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    contact_topics: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_time: Mapped[str | None] = mapped_column(String(250), nullable=True)
    user: Mapped["User"] = relationship(lazy="selectin")  # type: ignore
