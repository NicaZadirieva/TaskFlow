from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, HTTPException

from app.executor.models import Executor
from app.github_label.models import GithubLabel
from app.github_label.repository import GithubLabelRepoDeps
from app.project.repository import ProjectRepositoryDeps
from app.task.access import require_assignees_in_tenant, require_project_in_tenant
from app.task.models import Task, TaskActivity
from app.task.schema import (
    CreateTaskExecutor,
    CreateTaskRequest,
    TaskFilters,
    TaskOut,
    TasksOut,
    TaskStatisticsOut,
    UpdateTaskRequest,
    UserShortOut,
)
from app.user.models import TenantRole, User

from .repository import TaskRepoDeps


class TaskService:
    async def get_statistics(self, user: User) -> TaskStatisticsOut:
        """Return statistics over tasks accessible to the active tenant user."""
        return TaskStatisticsOut.model_validate(
            await self.task_repo.get_statistics(user, datetime.now(UTC))
        )

    def __init__(
        self,
        task_repo: TaskRepoDeps,
        github_label_repo: GithubLabelRepoDeps,
        project_repo: ProjectRepositoryDeps,
    ):
        self.task_repo = task_repo
        self.github_label_repo = github_label_repo
        self.project_repo = project_repo

    # ---------- write ----------

    async def update_task(
        self, task_id: int, user: User, dto: UpdateTaskRequest
    ) -> int:
        session = self.task_repo.db_session
        task = await self.task_repo.get_by_id(task_id, user, for_update=True)
        if task is None:
            raise HTTPException(404, "Task not found")
        if task.version != dto.version:
            raise HTTPException(409, "Task version is out of date")
        try:
            if task.status != dto.status:
                session.add(
                    TaskActivity(
                        task_id=task.id,
                        tenant_id=user.tenant_id,
                        actor_id=user.id,
                        kind="status",
                        details={"from": task.status.value, "to": dto.status.value},
                    )
                )
            task.updated_at = datetime.now(UTC)
            for field, value in dto.model_dump(exclude={"version", "tags"}).items():
                setattr(task, field, value)
            await self.github_label_repo.clear_task_tags(task_id)
            for name in dict.fromkeys(tag.name for tag in dto.tags):
                await self.github_label_repo.attach_or_create(
                    task_id, user.tenant_id, name, commit=False
                )
            await self.task_repo.save(task, commit=False)
            version = task.version
            await session.commit()
            return version
        except Exception:
            await session.rollback()
            raise

    async def update_project(
        self, task_id: int, user: User, project_id: int | None
    ) -> None:
        task = await self.task_repo.get_by_id(task_id, user)
        if task is None:
            raise HTTPException(404, "Task not found")
        if project_id is not None:
            await require_project_in_tenant(
                self.task_repo.db_session, project_id, user.tenant_id
            )
        task.project_id = project_id
        await self.task_repo.save(task)

    async def create_task(
        self,
        tenant_id: int,
        user_id: int,
        dto: CreateTaskRequest,
    ) -> Task:
        session = self.task_repo.db_session
        try:
            if dto.project_id is not None:
                await require_project_in_tenant(session, dto.project_id, tenant_id)
            if dto.executors:
                assignee_ids = {executor.user_id for executor in dto.executors}
                await require_assignees_in_tenant(session, assignee_ids, tenant_id)

            task = Task(
                tenant_id=tenant_id,
                created_by=user_id,
                title=dto.title,
                project_id=dto.project_id,
                description=dto.description,
                status=dto.status,
                priority=dto.priority,
                due_date=dto.due_date,
                estimated_budget=dto.estimated_budget,
                actual_budget=dto.actual_budget,
                estimated_hours=dto.estimated_hours,
                actual_hours=dto.actual_hours,
                note=dto.note,
                task_images=dto.task_images,
                executors=[],
            )
            new_task = await self.task_repo.save(task, commit=False)
            session.add(
                TaskActivity(
                    task_id=new_task.id,
                    tenant_id=tenant_id,
                    actor_id=user_id,
                    kind="status",
                    details={"from": None, "to": dto.status.value},
                )
            )
            for assignment in dto.executors or []:
                session.add(
                    TaskActivity(
                        task_id=new_task.id,
                        tenant_id=tenant_id,
                        actor_id=user_id,
                        kind="assigned",
                        details={
                            "user_id": assignment.user_id,
                            "role": assignment.role_in_task,
                            "name": assignment.login,
                        },
                    )
                )
            for tag in dto.tags or []:
                await self.github_label_repo.attach_or_create(
                    new_task.id, tenant_id, tag.name, commit=False
                )
            if dto.executors:
                executors = await self._create_executors(
                    new_task, user_id, dto.executors
                )
                session.add_all(executors)

            await session.commit()
            return new_task
        except Exception:
            await session.rollback()
            raise

    async def _create_executors(
        self, task: Task, assigned_by: int, assignments: list[CreateTaskExecutor]
    ) -> list[Executor]:
        executors = []
        for assignment in assignments:
            hourly_rate = await self.project_repo.get_hourly_rate(
                task.tenant_id,
                task.project_id,
                assignment.user_id,
                assignment.role_in_task,
            )
            executors.append(
                Executor(
                    user_id=assignment.user_id,
                    task_id=task.id,
                    tenant_id=task.tenant_id,
                    role_in_task=assignment.role_in_task,
                    hours=assignment.hours,
                    planned=assignment.planned,
                    hourly_rate=hourly_rate,
                    assigned_by=assigned_by,
                    is_active=True,
                    removed=False,
                )
            )
        return executors

    async def list_activity(self, task_id: int, user: User):
        """Return task activity; raise 404 for inaccessible tasks."""
        from app.task.schema import TaskActivityOut

        if await self.task_repo.get_by_id(task_id, user) is None:
            raise HTTPException(404, "Task not found")
        rows = await self.task_repo.list_activity(task_id, user)
        return [
            TaskActivityOut(
                id=event.id,
                actor_id=event.actor_id,
                actor_name=name,
                kind=event.kind,
                details=event.details,
                created_at=event.created_at,
                can_allow_hours_edit=(
                    event.kind == "hours_added"
                    and user.role == TenantRole.OWNER
                    and not event.details.get("edit_allowed", False)
                ),
                can_edit_hours=(
                    event.kind == "hours_added"
                    and user.role in (TenantRole.OWNER, TenantRole.TEAM)
                    and event.details.get("user_id") == user.id
                    and event.details.get("edit_allowed", False)
                ),
            )
            for event, name in rows
            if not (
                user.role == TenantRole.CLIENT
                and event.kind == "status"
                and "BACKLOG" in (event.details.get("from"), event.details.get("to"))
            )
        ]

    async def mark_estimation_failed(self, task_id: int, user: User) -> None:
        """Record an incorrect estimate once; reject forbidden or inaccessible tasks."""
        if user.role not in (TenantRole.OWNER, TenantRole.TEAM):
            raise HTTPException(403, "Owner or team access required")
        session = self.task_repo.db_session
        try:
            task = await self.task_repo.get_by_id(task_id, user, for_update=True)
            if task is None:
                raise HTTPException(404, "Task not found")
            if task.estimation_failed:
                return
            task.estimation_failed = True
            task.updated_at = datetime.now(UTC)
            session.add(
                TaskActivity(
                    task_id=task.id,
                    tenant_id=user.tenant_id,
                    actor_id=user.id,
                    kind="estimation_failed",
                    details={},
                )
            )
            await self.task_repo.save(task, commit=False)
            await session.commit()
        except Exception:
            await session.rollback()
            raise

    async def add_comment(self, task_id: int, user: User, text: str) -> None:
        """Persist a comment for a visible task, or raise 404/422."""
        if not text.strip():
            raise HTTPException(422, "Comment cannot be empty")
        if await self.task_repo.get_by_id(task_id, user) is None:
            raise HTTPException(404, "Task not found")
        session = self.task_repo.db_session
        session.add(
            TaskActivity(
                task_id=task_id,
                tenant_id=user.tenant_id,
                actor_id=user.id,
                kind="comment",
                details={"text": text.strip()},
            )
        )
        await session.commit()

    # ---------- read ----------

    async def get_task(self, task_id: int, user: User) -> TaskOut:
        task = await self.task_repo.get_by_id(task_id, user)
        if task is None:
            raise HTTPException(404, "Task not found")
        totals = await self.task_repo.get_executor_totals_by_task_ids(
            [task.id], user.tenant_id
        )
        return TaskOut.model_validate(task).model_copy(
            update={
                key: value or None for key, value in totals.get(task.id, {}).items()
            }
        )

    async def list_tasks(
        self,
        user: User,
        filters: TaskFilters,
        user_ids: list[int] | None = None,
    ) -> TasksOut:
        items = await self.task_repo.list_tasks(user, filters, user_ids)
        total = await self.task_repo.count(user, filters, user_ids)
        totals = await self.task_repo.get_executor_totals_by_task_ids(
            [task.id for task in items], user.tenant_id
        )

        zero = Decimal(0)
        enriched: list[TaskOut] = []
        total_planned = zero
        total_hours = zero

        for task in items:
            task_totals = totals.get(task.id, {})
            total_planned += task_totals.get("executors_estimated_hours", zero)
            total_hours += task_totals.get("executors_actual_hours", zero)

            enriched.append(
                TaskOut.model_validate(task).model_copy(
                    update={key: value or None for key, value in task_totals.items()}
                )
            )

        return TasksOut(
            items=enriched,
            total=total,
            limit=filters.limit,
            offset=filters.offset,
            total_planned=total_planned,
            total_hours=total_hours,
        )

    async def list_my_tasks(
        self,
        user: User,
        filters: TaskFilters,
    ) -> TasksOut:
        return await self.list_tasks(
            user=user,
            filters=filters,
            user_ids=[user.id],
        )

    async def get_filter_assignees(self, user: User) -> list[UserShortOut]:
        data = await self.task_repo.get_filter_assignees(user)
        return [
            UserShortOut(
                user_id=e.id,
                login=e.login,
                email=e.email,
                name=e.name,
            )
            for e in data
        ]

    async def get_filter_tags(self, user: User) -> list[GithubLabel]:
        return await self.task_repo.get_filter_tags(user)


def get_task_service(
    task_repo: TaskRepoDeps,
    github_label_repo: GithubLabelRepoDeps,
    project_repo: ProjectRepositoryDeps,
) -> TaskService:
    return TaskService(task_repo, github_label_repo, project_repo)


TaskServiceDeps = Annotated[TaskService, Depends(get_task_service)]
