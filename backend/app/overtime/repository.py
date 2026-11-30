from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.executor.models import Executor
from app.overtime.service import project_overtime_warnings, summarize_overtime
from app.task.access import task_scope
from app.task.models import Task, TaskActivity
from app.user.models import TenantRole, User


def _assignments_query(user: User, project_id: int | None = None):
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
    return query


async def _entries_for_assignments(session, user: User, assignments: list):
    user_ids = {assignment.user_id for assignment in assignments}
    if not user_ids:
        return []
    events = await session.scalars(
        select(TaskActivity)
        .where(
            TaskActivity.tenant_id == user.tenant_id,
            TaskActivity.kind == "hours_added",
            TaskActivity.details["user_id"].as_integer().in_(user_ids),
        )
        .order_by(TaskActivity.id)
    )
    return [{**event.details, "id": event.id} for event in events]


async def get_project_overtime_warnings(session, user: User):
    """Load only visible internal assignments; clients receive no overtime warnings."""
    if user.role == TenantRole.CLIENT:
        return []
    query = _assignments_query(user).options(
        selectinload(Executor.task).selectinload(Task.project)
    )
    assignments = list(await session.scalars(query))
    entries = await _entries_for_assignments(session, user, assignments)
    return project_overtime_warnings(assignments, entries)


async def get_overtime_statistics(session, user: User, project_id: int | None):
    """Return internal analytics scoped to visible current assignments and their tenant."""
    if user.role == TenantRole.CLIENT:
        return None
    assignments = list(await session.scalars(_assignments_query(user, project_id)))
    # Daily totals include the same specialist's other tasks and projects.
    entries = await _entries_for_assignments(session, user, assignments)
    return summarize_overtime(assignments, entries)
