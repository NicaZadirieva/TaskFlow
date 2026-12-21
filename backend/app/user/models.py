from datetime import time
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.db import Base


class TenantRole(PyEnum):
    OWNER = "OWNER"  # ты (фрилансер)
    CLIENT = "CLIENT"  # заказчик
    TEAM = "TEAM"  # твои помощники (если будут)


class User(Base):
    __tablename__ = "user"
    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_user_tenant_email"),
        UniqueConstraint("id", "tenant_id", name="uq_user_id_tenant"),
        CheckConstraint(
            "qualification_level BETWEEN 1 AND 5", name="ck_user_qualification_level"
        ),
        CheckConstraint(
            "rate_calculation_type IN ('ordinary', 'extended')",
            name="ck_user_rate_calculation_type",
        ),
        CheckConstraint("rate_threshold_hours >= 0", name="ck_user_rate_threshold"),
        CheckConstraint(
            "rate_k1 > 0 AND rate_k2 > 0", name="ck_user_rate_coefficients"
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenant.id"), nullable=False, index=True
    )

    role: Mapped[TenantRole] = mapped_column(
        Enum(TenantRole), default=TenantRole.CLIENT
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    login: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # дефолтное значение для всех ролей текущего юзера и всех задач
    hourly_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rate_calculation_type: Mapped[str] = mapped_column(
        String(12), nullable=False, default="ordinary", server_default="ordinary"
    )
    rate_threshold_hours: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False, default=Decimal(0), server_default="0"
    )
    rate_k1: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal(1), server_default="1"
    )
    rate_k2: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal(1), server_default="1"
    )
    qualification_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    qualification_rows: Mapped[list["UserQualification"]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="UserQualification.position",
    )
    role_rates: Mapped[list["UserRoleRate"]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="UserRoleRate.role",
    )
    schedule_row: Mapped["UserWorkSchedule | None"] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
        uselist=False,
    )

    @property
    def qualifications(self) -> list[dict]:
        """Return ordered role levels using the public API representation."""
        return [
            {"role": row.role, "level": row.level} for row in self.qualification_rows
        ]

    @qualifications.setter
    def qualifications(self, values: list[dict]) -> None:
        existing = {row.role: row for row in self.qualification_rows}
        rows = []
        for index, value in enumerate(values):
            row = existing.get(value["role"])
            if row is None:
                row = UserQualification(role=value["role"])
            row.level = value["level"]
            row.position = index
            rows.append(row)
        self.qualification_rows = rows

    @property
    def work_schedule(self) -> dict | None:
        """Return the optional schedule using the public API representation."""
        row = self.schedule_row
        if row is None:
            return None
        return {
            "strategy": row.strategy,
            "start": row.start.isoformat(),
            "end": row.end.isoformat(),
            "daily_hours": str(row.daily_hours),
            "timezone": row.timezone,
        }

    @work_schedule.setter
    def work_schedule(self, value: dict | None) -> None:
        from app.overtime.schema import WorkSchedule

        if value is None:
            self.schedule_row = None
        else:
            schedule = WorkSchedule.model_validate(value)
            if self.schedule_row is None:
                self.schedule_row = UserWorkSchedule()
            self.schedule_row.strategy = schedule.strategy
            self.schedule_row.start = schedule.start
            self.schedule_row.end = schedule.end
            self.schedule_row.daily_hours = schedule.daily_hours
            self.schedule_row.timezone = schedule.timezone

    tenant: Mapped["Tenant"] = relationship(back_populates="users")  # type: ignore  # noqa: F821
    executors: Mapped[list["Executor"]] = relationship(  # type: ignore  # noqa: F821
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="Executor.user_id",
        overlaps="project_executor_rate",
    )

    def __init__(
        self,
        login: str,
        tenant_id: int | None,
        role: TenantRole,
        name: str,
        email: str,
        password_hash: str,
        is_active: bool = True,
        hourly_rate: int | None = None,
        rate_calculation_type: str = "ordinary",
        rate_threshold_hours: Decimal = Decimal(0),
        rate_k1: Decimal = Decimal(1),
        rate_k2: Decimal = Decimal(1),
        qualification_level: int | None = None,
        qualifications: list[dict] | None = None,
        work_schedule: dict | None = None,
    ):
        if tenant_id is not None:
            self.tenant_id = tenant_id
        self.login = login
        self.role = role
        self.name = name
        self.email = email
        self.password_hash = password_hash
        self.is_active = is_active
        self.hourly_rate = hourly_rate
        self.rate_calculation_type = rate_calculation_type
        self.rate_threshold_hours = rate_threshold_hours
        self.rate_k1 = rate_k1
        self.rate_k2 = rate_k2
        self.qualification_level = qualification_level
        self.qualifications = qualifications or []
        self.work_schedule = work_schedule


class UserQualification(Base):
    __tablename__ = "user_qualification"
    __table_args__ = (
        UniqueConstraint("user_id", "role", name="uq_user_qualification_role"),
        CheckConstraint(
            "level BETWEEN 1 AND 5", name="ck_user_qualification_level_range"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(15))
    level: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)


class UserRoleRate(Base):
    __tablename__ = "user_role_rate"
    __table_args__ = (
        UniqueConstraint("user_id", "role", name="uq_user_role_rate_role"),
        CheckConstraint("hourly_rate >= 0", name="ck_user_role_rate_nonnegative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(15), nullable=False)
    hourly_rate: Mapped[int] = mapped_column(Integer, nullable=False)


class UserWorkSchedule(Base):
    __tablename__ = "user_work_schedule"
    __table_args__ = (
        CheckConstraint(
            "strategy IN ('interval', 'daily_norm')", name="ck_user_schedule_strategy"
        ),
        CheckConstraint(
            "daily_hours > 0 AND daily_hours <= 24", name="ck_user_schedule_hours"
        ),
        CheckConstraint('"start" <> "end"', name="ck_user_schedule_interval"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )
    strategy: Mapped[str] = mapped_column(String(20))
    start: Mapped[time] = mapped_column(Time)
    end: Mapped[time] = mapped_column(Time)
    daily_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
