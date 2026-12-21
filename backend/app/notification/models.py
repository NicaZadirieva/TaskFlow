from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("id", "tenant_id", name="uq_notification_id_tenant"),
        ForeignKeyConstraint(
            ["owner_id", "tenant_id"],
            ["user.id", "user.tenant_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["project_id", "tenant_id"],
            ["project.id", "project.tenant_id"],
            ondelete="RESTRICT",
        ),
        Index("ix_notification_owner_created", "owner_id", text("created_at DESC")),
        Index("ix_notification_queue", "notification_type", "sent_at", "created_at"),
        Index("ix_notification_owner_view", "owner_id", "notification_type", "view_at"),
        Index(
            "uq_notification_open_budget_owner_project",
            "owner_id",
            "project_id",
            "notification_type",
            unique=True,
            postgresql_where=text(
                "status = 'open' AND notification_type = 'budget_overrun'"
            ),
            sqlite_where=text(
                "status = 'open' AND notification_type = 'budget_overrun'"
            ),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False)
    project_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notification_type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, default="open", server_default="open"
    )
    view_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TaskDeadlineAlert(Base):
    __tablename__ = "task_deadline_alerts"
    __table_args__ = (
        Index(
            "uq_task_deadline_alert_open_task_type",
            "task_id",
            "alert_type",
            unique=True,
            postgresql_where=text("status = 'open'"),
            sqlite_where=text("status = 'open'"),
        ),
        ForeignKeyConstraint(
            ["task_id", "tenant_id"],
            ["task.id", "task.tenant_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["notification_id", "tenant_id"],
            ["notifications.id", "notifications.tenant_id"],
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    notification_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    alert_type: Mapped[str] = mapped_column(String(30), nullable=False)
    old_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recommended_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(12), nullable=False, default="open", server_default="open"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
