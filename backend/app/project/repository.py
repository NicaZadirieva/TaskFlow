from typing import Annotated

from fastapi import Depends
from sqlalchemy import delete, exists, or_, select

from app.executor.models import Executor
from app.project.models import Project, ProjectClient, ProjectRate
from app.shared.db import DbSessionDeps
from app.task.access import active_assignment, task_scope
from app.task.models import Status, Task
from app.user.models import TenantRole, User


class ProjectRepository:
    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def get_hourly_rate(
        self, tenant_id: int, project_id: int | None, user_id: int, role: str
    ) -> int | None:
        rate = await self._get_project_hourly_rate(
            tenant_id, project_id, user_id, role
        )
        if rate is not None:
            return rate
        return await self.db_session.scalar(
            select(User.hourly_rate).where(
                User.id == user_id, User.tenant_id == tenant_id
            )
        )

    async def _get_project_hourly_rate(
        self, tenant_id: int, project_id: int | None, user_id: int, role: str
    ) -> int | None:
        if project_id is None:
            return None
        stmt = (
            select(ProjectRate.hourly_rate)
            .join(Project, Project.id == ProjectRate.project_id)
            .where(
                ProjectRate.project_id == project_id,
                ProjectRate.user_id == user_id,
                ProjectRate.role == role,
                Project.tenant_id == tenant_id,
            )
        )
        return await self.db_session.scalar(stmt)

    async def list_project_rates(self, project_id: int) -> list[ProjectRate]:
        return list(
            await self.db_session.scalars(
                select(ProjectRate)
                .where(ProjectRate.project_id == project_id)
                .order_by(ProjectRate.id)
            )
        )

    async def replace_project_rates(
        self, project_id: int, rates, tenant_id: int, changed_keys: set[tuple[int, str]]
    ) -> None:
        """Save rates and refresh affected active assignments in one transaction."""
        await self.db_session.execute(
            delete(ProjectRate).where(ProjectRate.project_id == project_id)
        )
        self.db_session.add_all(
            [ProjectRate(project_id=project_id, **rate.model_dump()) for rate in rates]
        )
        await self.db_session.flush()
        if changed_keys:
            await self._refresh_changed_assignment_rates(
                project_id, tenant_id, changed_keys
            )
        await self.db_session.commit()

    async def _refresh_changed_assignment_rates(
        self, project_id: int, tenant_id: int, changed_keys: set[tuple[int, str]]
    ) -> None:
        assignments = await self.db_session.scalars(
            select(Executor)
            .join(Task, Task.id == Executor.task_id)
            .where(
                Task.project_id == project_id,
                Task.tenant_id == tenant_id,
                Executor.tenant_id == tenant_id,
                Executor.user_id.in_({user_id for user_id, _ in changed_keys}),
                Executor.is_active.is_(True),
                Executor.removed.is_(False),
            )
        )
        for assignment in assignments:
            if (assignment.user_id, assignment.role_in_task) in changed_keys:
                assignment.hourly_rate = await self.get_hourly_rate(
                    tenant_id,
                    project_id,
                    assignment.user_id,
                    assignment.role_in_task,
                )

    async def get_started_task_assignee_ids(
        self, project_id: int, tenant_id: int
    ) -> set[int]:
        """Return assignees with started or completed tasks, including history."""
        return set(
            await self.db_session.scalars(
                select(Executor.user_id)
                .join(Task, Task.id == Executor.task_id)
                .where(
                    Task.project_id == project_id,
                    Task.tenant_id == tenant_id,
                    Executor.tenant_id == tenant_id,
                    Task.status.in_([Status.IN_PROGRESS, Status.DONE]),
                )
            )
        )

    async def get_rate_locked_user_ids(
        self, project_id: int, tenant_id: int
    ) -> set[int]:
        """Return active assignees whose rates are locked in a started project."""
        started = await self.db_session.scalar(
            select(Task.id)
            .where(
                Task.project_id == project_id,
                Task.tenant_id == tenant_id,
                Task.status.in_([Status.IN_PROGRESS, Status.DONE]),
            )
            .limit(1)
        )
        if started is None:
            return set()
        return set(
            await self.db_session.scalars(
                select(Executor.user_id)
                .join(Task, Task.id == Executor.task_id)
                .where(
                    Task.project_id == project_id,
                    Task.tenant_id == tenant_id,
                    Executor.tenant_id == tenant_id,
                    Executor.is_active.is_(True),
                    Executor.removed.is_(False),
                )
            )
        )

    async def is_active_client_in_tenant(self, client_id: int, tenant_id: int) -> bool:
        stmt = (
            select(User.id)
            .where(
                User.id == client_id,
                User.tenant_id == tenant_id,
                User.role == TenantRole.CLIENT,
                User.is_active.is_(True),
            )
            .with_for_update(read=True)
        )
        return await self.db_session.scalar(stmt) is not None

    async def save_project(self, project: Project) -> Project:
        self.db_session.add(project)
        await self.db_session.commit()
        await self.db_session.refresh(project)
        return project

    async def list_accessible_projects(
        self, user: User, project_id: int | None = None
    ) -> list[Project]:
        stmt = select(Project).where(Project.tenant_id == user.tenant_id)
        if project_id is not None:
            stmt = stmt.where(Project.id == project_id)
        if user.role == TenantRole.CLIENT:
            stmt = stmt.where(
                or_(
                    Project.client_id == user.id,
                    exists().where(
                        ProjectClient.project_id == Project.id,
                        ProjectClient.user_id == user.id,
                    ),
                )
            )
        elif user.role == TenantRole.TEAM:
            stmt = stmt.where(
                exists().where(
                    Task.project_id == Project.id,
                    Task.tenant_id == Project.tenant_id,
                    active_assignment(user.id),
                )
            )
        return list(
            await self.db_session.scalars(stmt.order_by(Project.name, Project.id))
        )

    async def list_accessible_project_tasks(
        self, user: User, project_ids: list[int]
    ) -> list[Task]:
        if not project_ids:
            return []
        stmt = (
            select(Task)
            .where(Task.project_id.in_(project_ids), task_scope(user))
            .order_by(Task.id)
        )
        return list(await self.db_session.scalars(stmt))


def get_project_repository(db_session: DbSessionDeps) -> ProjectRepository:
    return ProjectRepository(db_session)


ProjectRepositoryDeps = Annotated[ProjectRepository, Depends(get_project_repository)]
