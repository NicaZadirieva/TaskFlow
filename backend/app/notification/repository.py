from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.notification.models import Notification, TaskDeadlineAlert
from app.project.models import Project
from app.task.models import Task
from app.task.schema import TaskDeadlineWarning
from app.user.models import TenantRole, User


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


async def sync_budget_overrun_notification(
    session: AsyncSession, project_id: int, tenant_id: int
) -> None:
    """Keep one durable owner notification while task budgets exceed the project cap."""
    project = await session.scalar(
        select(Project)
        .where(Project.id == project_id, Project.tenant_id == tenant_id)
        .with_for_update()
    )
    if project is None:
        return
    planned_budget = await session.scalar(
        select(func.coalesce(func.sum(Task.estimated_budget), 0)).where(
            Task.project_id == project_id,
            Task.tenant_id == tenant_id,
        )
    )
    planned_budget = Decimal(planned_budget or 0)
    project_budget = Decimal(project.budget) if project.budget is not None else None
    exceeded = project_budget is not None and planned_budget > project_budget
    now = datetime.now(UTC)
    existing = list(
        await session.scalars(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.project_id == project_id,
                Notification.notification_type == "budget_overrun",
                Notification.status == "open",
            )
        )
    )
    if not exceeded:
        for notification in existing:
            notification.status = "resolved"
            notification.resolved_at = now
        return

    users = list(
        await session.scalars(
            select(User).where(
                User.tenant_id == tenant_id,
                User.role == TenantRole.OWNER,
                User.is_active.is_(True),
            )
        )
    )
    by_owner = {notification.owner_id: notification for notification in existing}
    overrun = planned_budget - project_budget
    payload = {
        "planned_budget": str(planned_budget),
        "project_budget": str(project_budget),
        "overrun": str(overrun),
    }
    for owner in users:
        notification = by_owner.get(owner.id)
        if notification is None:
            notification = Notification(
                tenant_id=tenant_id,
                owner_id=owner.id,
                project_id=project_id,
                notification_type="budget_overrun",
                title=f"План задач превышает бюджет проекта «{project.name}»",
                payload=payload,
            )
            session.add(notification)
        else:
            notification.payload = payload
            notification.title = f"План задач превышает бюджет проекта «{project.name}»"


async def sync_task_deadline_notifications(
    session: AsyncSession, user: User, warnings: list[TaskDeadlineWarning]
) -> None:
    """Keep one durable owner notification for each active task deadline warning."""
    if user.role != TenantRole.OWNER:
        return
    current_by_key = {(warning.task_id, warning.kind): warning for warning in warnings}
    existing = list(
        await session.scalars(
            select(TaskDeadlineAlert).where(
                TaskDeadlineAlert.tenant_id == user.tenant_id,
                TaskDeadlineAlert.status == "open",
            )
        )
    )
    existing_by_key = {
        (alert.task_id, alert.alert_type): alert for alert in existing
    }
    now = datetime.now(UTC)
    for key, alert in existing_by_key.items():
        if key in current_by_key:
            continue
        alert.status = "resolved"
        alert.resolved_at = now
        notification = (
            await session.get(Notification, alert.notification_id)
            if alert.notification_id is not None
            else None
        )
        if notification is not None:
            notification.status = "resolved"
            notification.resolved_at = now
    for key, warning in current_by_key.items():
        alert = existing_by_key.get(key)
        notification = (
            await session.get(Notification, alert.notification_id)
            if alert is not None and alert.notification_id is not None
            else None
        )
        old_deadline = _as_utc(warning.due_date)
        recommended = _as_utc(warning.project_deadline or warning.expected_finish)
        payload = {
            "task_id": warning.task_id,
            "alert_type": warning.kind,
            "old_deadline": old_deadline.isoformat() if old_deadline else None,
            "recommended_deadline": recommended.isoformat() if recommended else None,
            "timezone": warning.timezone,
        }
        if notification is None:
            notification = Notification(
                tenant_id=user.tenant_id,
                owner_id=user.id,
                project_id=warning.project_id,
                notification_type="task_deadline",
                title=f"Срок задачи требует внимания: {warning.title}",
                payload=payload,
            )
            session.add(notification)
            await session.flush()
        else:
            notification.title = f"Срок задачи требует внимания: {warning.title}"
            notification.payload = payload
            if notification.status != "open":
                notification.status = "open"
                notification.view_at = None
                notification.resolved_at = None
        if alert is None or alert.status != "open":
            alert = TaskDeadlineAlert(
                task_id=warning.task_id,
                tenant_id=user.tenant_id,
                notification_id=notification.id,
                alert_type=warning.kind,
                old_deadline=old_deadline,
                recommended_deadline=recommended,
            )
            session.add(alert)
        else:
            alert.notification_id = notification.id
            alert.old_deadline = old_deadline
            alert.recommended_deadline = recommended

