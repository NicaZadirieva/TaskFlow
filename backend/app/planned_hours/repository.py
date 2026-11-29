from typing import Annotated

from fastapi import Depends
from sqlalchemy import func, select

from app.executor.models import Executor
from app.project.models import Project
from app.shared.db import DbSessionDeps
from app.task.access import task_scope
from app.task.models import Task, TaskActivity
from app.user.models import TenantRole, User


class PlannedHoursRepository:
    def __init__(self, session: DbSessionDeps):
        self.session = session

    async def assignments(self, user: User):
        """Return visible active assignments, excluding clients and foreign users."""
        stmt = (
            select(Executor, Task, User.name, Project.name)
            .join(Task, Task.id == Executor.task_id)
            .join(User, User.id == Executor.user_id)
            .outerjoin(Project, Project.id == Task.project_id)
            .where(
                task_scope(user),
                Executor.tenant_id == user.tenant_id,
                User.tenant_id == user.tenant_id,
                User.is_active.is_(True),
                Executor.is_active.is_(True),
                Executor.removed.is_(False),
            )
            .order_by(Task.id.desc(), Executor.id)
        )
        if user.role != TenantRole.OWNER:
            stmt = stmt.where(Executor.user_id == user.id)
        return (await self.session.execute(stmt)).all()

    async def reviews(self, task_ids: list[int], tenant_id: int):
        """Load review events in order so the newest review wins per assignment."""
        return list(
            await self.session.scalars(
                select(TaskActivity)
                .where(
                    TaskActivity.task_id.in_(task_ids),
                    TaskActivity.tenant_id == tenant_id,
                    TaskActivity.kind == "planned_hours_review",
                )
                .order_by(TaskActivity.id)
            )
        )

    async def assignment(self, assignment_id: int, task_id: int, tenant_id: int):
        """Lock an active tenant assignment, or return None if unavailable."""
        return await self.session.scalar(
            select(Executor)
            .join(User, User.id == Executor.user_id)
            .where(
                Executor.id == assignment_id,
                Executor.task_id == task_id,
                Executor.tenant_id == tenant_id,
                Executor.removed.is_(False),
                Executor.is_active.is_(True),
                User.tenant_id == tenant_id,
                User.is_active.is_(True),
            )
            .with_for_update(of=Executor)
            .execution_options(populate_existing=True)
        )

    async def project_totals(self, project_ids: set[int], tenant_id: int):
        """Return planned totals including historical assignments, as projects do."""
        rows = await self.session.execute(
            select(
                Task.project_id,
                func.coalesce(func.sum(Executor.planned), 0),
                func.coalesce(func.sum(Executor.planned * Executor.hourly_rate), 0),
            )
            .join(Executor, Executor.task_id == Task.id)
            .where(
                Task.project_id.in_(project_ids),
                Task.tenant_id == tenant_id,
                Executor.tenant_id == tenant_id,
            )
            .group_by(Task.project_id)
        )
        return {project_id: (hours, budget) for project_id, hours, budget in rows}


PlannedHoursRepoDeps = Annotated[PlannedHoursRepository, Depends()]
