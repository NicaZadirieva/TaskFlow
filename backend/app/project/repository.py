from typing import Annotated

from fastapi import Depends
from sqlalchemy import delete, exists, or_, select
from sqlalchemy.orm import selectinload

from app.executor.models import Executor
from app.overtime.models import TimeEntry
from app.project.models import (
    Project,
    ProjectClient,
    ProjectExecutor,
    ProjectExecutorRate,
    ProjectRate,
)
from app.shared.db import DbSessionDeps
from app.task.access import active_assignment, task_scope
from app.task.models import Task
from app.user.models import TenantRole, User, UserRoleRate


class ProjectRepository:
    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def get_project_for_update(
        self, project_id: int, tenant_id: int
    ) -> Project | None:
        """Lock one tenant-scoped project before budget or rate mutations."""
        return await self.db_session.scalar(
            select(Project)
            .where(Project.id == project_id, Project.tenant_id == tenant_id)
            .with_for_update()
        )

    async def get_hourly_rate(
        self, tenant_id: int, project_id: int | None, user_id: int, role: str
    ) -> int | None:
        rate = await self._get_project_hourly_rate(
            tenant_id, project_id, user_id, role
        )
        if rate is not None:
            return rate
        role_rate = await self.db_session.scalar(
            select(UserRoleRate.hourly_rate)
            .where(
                UserRoleRate.user_id == user_id,
                UserRoleRate.role == role,
            )
        )
        if role_rate is not None:
            return role_rate
        return await self.db_session.scalar(
            select(User.hourly_rate).where(User.id == user_id, User.tenant_id == tenant_id)
        )

    async def get_project_executor(
        self, tenant_id: int, project_id: int, user_id: int
    ) -> ProjectExecutor | None:
        """Return a tenant-scoped project roster member."""
        return await self.db_session.scalar(
            select(ProjectExecutor).where(
                ProjectExecutor.tenant_id == tenant_id,
                ProjectExecutor.project_id == project_id,
                ProjectExecutor.user_id == user_id,
            )
        )

    async def get_project_executor_rate(
        self, project_executor_id: int, role: str
    ) -> ProjectExecutorRate | None:
        """Return the configured role rate for a project roster member."""
        return await self.db_session.scalar(
            select(ProjectExecutorRate).where(
                ProjectExecutorRate.project_executor_id == project_executor_id,
                ProjectExecutorRate.role == role,
            )
        )

    async def get_or_create_project_executor_rate(
        self,
        tenant_id: int,
        project_id: int,
        project_executor: ProjectExecutor,
        role: str,
        hourly_rate_override: int | None = None,
    ) -> ProjectExecutorRate:
        """Freeze the effective role rate and the user's tariff for this project."""
        snapshot = await self.get_project_executor_rate(project_executor.id, role)
        if snapshot is not None:
            if (
                hourly_rate_override is not None
                and hourly_rate_override != snapshot.hourly_rate
            ):
                raise ValueError("Assignment rate differs from the project role snapshot")
            return snapshot
        user = await self.db_session.scalar(
            select(User).where(User.id == project_executor.user_id, User.tenant_id == tenant_id)
        )
        if user is None:
            raise ValueError("Project executor user not found")
        project_rate = await self._get_project_hourly_rate(
            tenant_id, project_id, user.id, role
        )
        if project_rate is not None:
            if hourly_rate_override is not None and hourly_rate_override != project_rate:
                raise ValueError("Assignment rate differs from the project role rate")
            hourly_rate = project_rate
        elif hourly_rate_override is not None:
            hourly_rate = hourly_rate_override
        else:
            role_rate = await self.db_session.scalar(
                select(UserRoleRate.hourly_rate).where(
                    UserRoleRate.user_id == user.id,
                    UserRoleRate.role == role,
                )
            )
            hourly_rate = role_rate if role_rate is not None else user.hourly_rate
        snapshot = ProjectExecutorRate(
            project_executor_id=project_executor.id,
            role=role,
            user_id=user.id,
            tenant_id=tenant_id,
            hourly_rate=hourly_rate or 0,
        )
        self.db_session.add(snapshot)
        await self.db_session.flush()
        return snapshot

    async def list_project_executors(
        self, project_id: int, tenant_id: int
    ) -> list[ProjectExecutor]:
        return list(
            await self.db_session.scalars(
                select(ProjectExecutor)
                .where(
                    ProjectExecutor.project_id == project_id,
                    ProjectExecutor.tenant_id == tenant_id,
                )
                .options(selectinload(ProjectExecutor.user))
                .order_by(ProjectExecutor.id)
            )
        )

    async def add_project_executor(
        self, project_id: int, user_id: int, tenant_id: int
    ) -> ProjectExecutor:
        executor = ProjectExecutor(
            project_id=project_id, user_id=user_id, tenant_id=tenant_id
        )
        self.db_session.add(executor)
        await self.db_session.commit()
        await self.db_session.refresh(executor)
        return executor

    async def delete_project_executor(self, executor: ProjectExecutor) -> None:
        await self.db_session.execute(
            delete(ProjectExecutorRate).where(
                ProjectExecutorRate.project_executor_id == executor.id
            )
        )
        await self.db_session.delete(executor)
        await self.db_session.commit()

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
        """Save roster rates and their immutable assignment snapshots atomically."""
        requested_users = {rate.user_id for rate in rates}
        project_executors = {}
        for user_id in requested_users:
            project_executor = await self.db_session.scalar(
                select(ProjectExecutor).where(
                    ProjectExecutor.project_id == project_id,
                    ProjectExecutor.user_id == user_id,
                    ProjectExecutor.tenant_id == tenant_id,
                )
            )
            if project_executor is None:
                project_executor = ProjectExecutor(
                    project_id=project_id, user_id=user_id, tenant_id=tenant_id
                )
                self.db_session.add(project_executor)
                await self.db_session.flush()
            project_executors[user_id] = project_executor

        requested_keys = {(rate.user_id, rate.role) for rate in rates}
        existing_snapshot_rows = list(
            await self.db_session.scalars(
                select(ProjectExecutorRate)
                .join(ProjectExecutor)
                .where(
                    ProjectExecutor.project_id == project_id,
                    ProjectExecutor.tenant_id == tenant_id,
                )
            )
        )
        for snapshot in existing_snapshot_rows:
            key = (snapshot.user_id, snapshot.role)
            if key not in requested_keys:
                has_assignment_history = await self.db_session.scalar(
                    select(Executor.id)
                    .where(Executor.project_executor_rate_id == snapshot.id)
                    .limit(1)
                )
                if has_assignment_history is None:
                    await self.db_session.delete(snapshot)

        for rate in rates:
            project_executor = project_executors[rate.user_id]
            snapshot = await self.db_session.scalar(
                select(ProjectExecutorRate).where(
                    ProjectExecutorRate.project_executor_id == project_executor.id,
                    ProjectExecutorRate.role == rate.role,
                )
            )
            user = await self.db_session.scalar(
                select(User).where(User.id == rate.user_id, User.tenant_id == tenant_id)
            )
            if user is None:
                continue
            if snapshot is None:
                snapshot = ProjectExecutorRate(
                    project_executor_id=project_executor.id,
                    role=rate.role,
                    user_id=rate.user_id,
                    tenant_id=tenant_id,
                    hourly_rate=rate.hourly_rate,
                )
                self.db_session.add(snapshot)
            else:
                has_assignment_history = await self.db_session.scalar(
                    select(Executor.id)
                    .where(Executor.project_executor_rate_id == snapshot.id)
                    .limit(1)
                )
                if has_assignment_history is None:
                    snapshot.hourly_rate = rate.hourly_rate

        await self.db_session.execute(
            delete(ProjectRate).where(ProjectRate.project_id == project_id)
        )
        self.db_session.add_all(
            [ProjectRate(project_id=project_id, **rate.model_dump()) for rate in rates]
        )
        await self.db_session.flush()
        await self.db_session.commit()

    async def list_project_entry_user_ids(
        self, project_id: int, tenant_id: int
    ) -> list[int]:
        """Return specialists with recorded time in the project to refresh their overtime."""
        statement = (
            select(TimeEntry.user_id)
            .where(
                TimeEntry.project_id == project_id,
                TimeEntry.tenant_id == tenant_id,
            )
            .distinct()
            .order_by(TimeEntry.user_id)
        )
        return list(await self.db_session.scalars(statement))

    async def get_active_specialist_ids(
        self, tenant_id: int, user_ids: set[int]
    ) -> set[int]:
        """Return active OWNER/TEAM users from the requested tenant subset."""
        if not user_ids:
            return set()
        statement = select(User.id).where(
            User.tenant_id == tenant_id,
            User.id.in_(user_ids),
            User.is_active.is_(True),
            User.role.in_([TenantRole.OWNER, TenantRole.TEAM]),
        )
        return set(await self.db_session.scalars(statement))

    async def get_project_assignee_ids_with_history(
        self, project_id: int, tenant_id: int
    ) -> set[int]:
        """Return every project assignee with an assignment, including removed rows."""
        return set(
            await self.db_session.scalars(
                select(Executor.user_id)
                .join(Task, Task.id == Executor.task_id)
                .where(
                    Task.project_id == project_id,
                    Task.tenant_id == tenant_id,
                    Executor.tenant_id == tenant_id,
                )
            )
        )

    async def get_rate_locked_user_ids(
        self, project_id: int, tenant_id: int
    ) -> set[tuple[int, str]]:
        """Return role rates locked by any assignment history in a project."""
        rows = await self.db_session.execute(
            select(Executor.user_id, Executor.role_in_task)
            .join(Task, Task.id == Executor.task_id)
            .where(
                Task.project_id == project_id,
                Task.tenant_id == tenant_id,
                Executor.tenant_id == tenant_id,
            )
        )
        return {(user_id, role) for user_id, role in rows}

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
