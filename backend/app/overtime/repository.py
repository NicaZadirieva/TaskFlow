from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.executor.models import Executor
from app.overtime.service import summarize_overtime
from app.task.access import task_scope
from app.task.models import Task, TaskActivity
from app.user.models import TenantRole, User


async def get_overtime_statistics(session, user: User, project_id: int | None):
    """Return internal analytics scoped to visible current assignments and their tenant."""
    if user.role == TenantRole.CLIENT:
        return None
    query = (
        select(Executor)
        .join(Task, Task.id == Executor.task_id)
        .join(User, User.id == Executor.user_id)
        .where(
            task_scope(user),
            Executor.tenant_id == user.tenant_id,
            User.tenant_id == user.tenant_id,
            User.is_active.is_(True),
            User.role.in_([TenantRole.OWNER, TenantRole.TEAM]),
            Executor.is_active.is_(True),
            Executor.removed.is_(False),
        )
        .options(selectinload(Executor.user))
    )
    if project_id is not None:
        query = query.where(Task.project_id == project_id)
    assignments = list(await session.scalars(query))
    if not assignments:
        return summarize_overtime([], [])
    user_ids = {assignment.user_id for assignment in assignments}
    # Daily totals must include the same specialist's other tasks and projects.
    events = await session.scalars(
        select(TaskActivity)
        .where(
            TaskActivity.tenant_id == user.tenant_id,
            TaskActivity.kind == "hours_added",
            TaskActivity.details["user_id"].as_integer().in_(user_ids),
        )
        .order_by(TaskActivity.id)
    )
    entries = [
        {**event.details, "id": event.id}
        for event in events
        if event.details.get("user_id") in user_ids
    ]
    return summarize_overtime(assignments, entries)
