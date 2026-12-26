from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.executor.models import Executor
from app.overtime.models import WorkHours
from app.overtime.schema import (
    OvertimeStatistics,
    ProjectOvertimeRule,
    ProjectOvertimeWarning,
    WorkSchedule,
)
from app.overtime.service import project_overtime_warnings, summarize_overtime
from app.project.models import Project
from app.task.models import Task
from app.user.models import TenantRole, User


async def replace_work_hours(
    session: AsyncSession,
    user_id: int,
    schedule: WorkSchedule | None,
    project_id: int | None = None,
) -> WorkHours | None:
    """Append a schedule version and retire the previous current version."""
    statement = select(WorkHours).where(
        WorkHours.user_id == user_id,
        WorkHours.project_id == project_id,
        WorkHours.is_current.is_(True),
    ).with_for_update()
    previous = await session.scalar(statement)
    if schedule is None:
        if previous is not None:
            previous.is_current = False
        return None
    if schedule.timezone is None:
        raise ValueError("Timezone is required when changing a work schedule")
    next_version = (previous.version + 1) if previous is not None else 1
    if previous is not None:
        previous.is_current = False
    current = WorkHours(
        user_id=user_id,
        project_id=project_id,
        work_strategy_type=schedule.strategy,
        work_interval_start=schedule.start if schedule.strategy == "interval" else None,
        work_interval_end=schedule.end if schedule.strategy == "interval" else None,
        work_daily_norm=schedule.daily_hours if schedule.strategy == "daily_norm" else None,
        timezone=schedule.timezone,
        version=next_version,
        supersedes_id=previous.id if previous is not None else None,
        is_current=True,
    )
    session.add(current)
    return current


async def _visible_assignments(
    session: AsyncSession, user: User, project_id: int | None = None
) -> list[Executor]:
    from app.task.access import task_scope

    statement = (
        select(Executor)
        .join(Task, Task.id == Executor.task_id)
        .options(
            selectinload(Executor.user),
            selectinload(Executor.task).selectinload(Task.project),
        )
        .where(
            task_scope(user),
            Executor.tenant_id == user.tenant_id,
            Executor.is_active.is_(True),
            Executor.removed.is_(False),
            User.tenant_id == user.tenant_id,
            User.is_active.is_(True),
            User.role.in_([TenantRole.OWNER, TenantRole.TEAM]),
        )
        .join(User, User.id == Executor.user_id)
    )
    if project_id is not None:
        statement = statement.where(Task.project_id == project_id)
    return list((await session.scalars(statement)).unique())


async def _visible_entries(
    session: AsyncSession, user: User, assignments: list[Executor]
) -> list[dict]:
    if not assignments:
        return []
    from app.executor.repository import ExecutorRepository

    repository = ExecutorRepository(session)
    entries = []
    for user_id in sorted({assignment.user_id for assignment in assignments}):
        entries.extend(await repository.get_work_entries(user.tenant_id, user_id))
    return entries


async def get_overtime_statistics(
    session: AsyncSession, user: User, project_id: int | None = None
) -> OvertimeStatistics | None:
    """Calculate visible internal assignment overtime; clients receive no analytics."""
    if user.role == TenantRole.CLIENT:
        return None
    assignments = await _visible_assignments(session, user, project_id)
    entries = await _visible_entries(session, user, assignments)
    return summarize_overtime(assignments, entries)


async def get_project_overtime_rule(
    session: AsyncSession, user: User, project_id: int | None
) -> ProjectOvertimeRule | None:
    """Return the saved project coefficient rule for internal users, if any."""
    if user.role == TenantRole.CLIENT or project_id is None:
        return None
    settings = await session.scalar(
        select(Project.overtime_rule_settings).where(
            Project.id == project_id,
            Project.tenant_id == user.tenant_id,
        )
    )
    return ProjectOvertimeRule.from_settings(settings)


async def get_project_overtime_warnings(
    session: AsyncSession, user: User
) -> list[ProjectOvertimeWarning]:
    """Calculate live overtime warnings; clients receive no warnings."""
    if user.role == TenantRole.CLIENT:
        return []
    assignments = await _visible_assignments(session, user)
    entries = await _visible_entries(session, user, assignments)
    return project_overtime_warnings(assignments, entries)
