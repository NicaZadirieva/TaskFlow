from datetime import datetime
from decimal import Decimal
from typing import Annotated, TypeGuard

from app.executor.models import Executor
from app.executor.repository import ExecutorRepoDeps
from app.executor.schema import (
    AddHoursToExecutorRequest,
    AddHoursToExecutorResponse,
    CreateExecutorRequest,
    OwnerChangeAssigneeHoursRequest,
    ReassignedUserTaskRequest,
    RemoveUserFromTaskRequest,
)
from app.overtime.schema import AssignmentScheduleRequest
from app.overtime.service import mark_overtime_estimates
from app.project.repository import ProjectRepositoryDeps
from app.task.access import require_qualified_roles
from app.task.models import TaskActivity
from app.user.models import TenantRole, User
from app.user.repository import UserRepoDeps
from fastapi import Depends, HTTPException
from sqlalchemy import select


# TODO: переименовать. Пользователь которого можно назначить исполнителем задачи
def _is_active_assignee(user: User | None) -> TypeGuard[User]:
    if user is None:
        return False
    return user.is_active and user.role in (TenantRole.OWNER, TenantRole.TEAM)


def _is_current_assignment(
    executor: Executor | None, assignment_id: int
) -> TypeGuard[Executor]:
    if executor is None:
        return False
    return executor.id == assignment_id and not executor.removed


# TODO: переименовать.
def _has_assignment_version_conflict(
    executor: Executor | None, version: int | None
) -> bool:
    if executor is None:
        return False
    if version is None:
        return False
    return executor.version != version


def _is_assignee_in_tenant(user: User | None, tenant_id: int) -> TypeGuard[User]:
    if not _is_active_assignee(user):
        return False
    return user.tenant_id == tenant_id


def can_add_assignee_hours(user: User, assignee_id: int) -> bool:
    """Allow owners to log hours for anyone, and team members for themselves."""
    if user.role == TenantRole.OWNER:
        return True
    return user.role == TenantRole.TEAM and assignee_id == user.id


class ExecutorService:
    async def change_work_schedule(
        self, tenant_id: int, dto: AssignmentScheduleRequest
    ) -> None:
        """Save a current assignment's override; null restores profile defaults."""
        assignment = await self.executor_repo.get_by_task_and_user(
            dto.task_id,
            dto.user_id,
            tenant_id,
            for_update=True,
            assignment_id=dto.assignment_id,
        )
        if assignment is None or assignment.removed or not assignment.is_active:
            raise HTTPException(404, "Active assignment not found")
        assignment.work_schedule = (
            dto.work_schedule.model_dump(mode="json") if dto.work_schedule else None
        )
        await self.executor_repo.save(assignment)

    def __init__(
        self,
        executor_repo: ExecutorRepoDeps,
        user_repo: UserRepoDeps,
        project_repo: ProjectRepositoryDeps,
    ):
        self.executor_repo = executor_repo
        self.user_repo = user_repo
        self.project_repo = project_repo

    async def permit_hours_edit(self, task_id: int, event_id: int, user: User) -> None:
        """Grant one correction of a scoped entry; only owners may grant it."""
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        event = await self.executor_repo.get_hours_entry(
            event_id, task_id, user.tenant_id, for_update=True
        )
        if event is None:
            raise HTTPException(404, "Hours entry not found")
        event.details = {**event.details, "edit_allowed": True, "approved_by": user.id}
        await self.executor_repo.db_session.commit()

    async def correct_hours_entry(
        self,
        task_id: int,
        event_id: int,
        hours: Decimal,
        user: User,
        local_started_at: datetime | None = None,
    ) -> None:
        """Correct the assignee's entry once and atomically adjust totals and audit."""
        if user.role not in (TenantRole.TEAM, TenantRole.OWNER):
            raise HTTPException(403, "Assignee access required")
        repo = self.executor_repo
        session = repo.db_session
        try:
            entry = await repo.get_hours_entry(event_id, task_id, user.tenant_id)
            if entry is None:
                raise HTTPException(404, "Hours entry not found")
            if entry.details.get("user_id") != user.id:
                raise HTTPException(403, "Cannot correct another assignee's hours")
            # либо измененное начало работы, либо предыдущее - изменяем только фактические часы
            if local_started_at is not None or entry.details.get("local_started_at"):
                await repo.lock_work_tasks(user.tenant_id, user.id)
            assignment = await repo.get_by_task_and_user(
                task_id,
                user.id,
                user.tenant_id,
                for_update=True,
                assignment_id=entry.details.get("assignment_id"),
            )
            # TODO: зачем еще раз вызывать
            entry = await repo.get_hours_entry(
                event_id, task_id, user.tenant_id, for_update=True
            )
            if (
                assignment is None
                or assignment.removed
                or not assignment.is_active
                or entry is None
                or entry.details.get("assignment_id") != assignment.id
            ):
                raise HTTPException(404, "Active assignment not found")
            if not entry.details.get("edit_allowed"):
                raise HTTPException(403, "Owner approval required")
            previous = Decimal(entry.details["hours"])
            previous_start = entry.details.get("local_started_at")
            corrected_start = (
                local_started_at.isoformat()
                if local_started_at is not None
                else previous_start
            )
            if corrected_start and hours > 24:
                raise HTTPException(422, "A work entry cannot exceed 24 hours")
            total = (assignment.hours or Decimal(0)) + hours - previous
            if total < 0 or total > Decimal("9999.99"):
                raise HTTPException(409, "Correction conflicts with assignment total")
            assignment.hours = total
            entry.details = {
                **entry.details,
                "hours": str(hours),
                **({"local_started_at": corrected_start} if corrected_start else {}),
                "edit_allowed": False,
            }
            session.add(
                TaskActivity(
                    task_id=task_id,
                    tenant_id=user.tenant_id,
                    actor_id=user.id,
                    # TODO: ввести kind="hours_corrected"
                    kind="hours_corrected",
                    details={
                        "entry_id": entry.id,
                        "user_id": user.id,
                        "from": str(previous),
                        "to": str(hours),
                        **(
                            {
                                "from_local_started_at": previous_start,
                                "local_started_at": corrected_start,
                            }
                            if corrected_start
                            # TODO: когда такое может быть
                            else {}
                        ),
                        "approved_by": entry.details.get("approved_by"),
                    },
                )
            )
            if entry.details.get("local_started_at"):
                await session.flush()
                await mark_overtime_estimates(repo, user.id, user.tenant_id, user.id)
            await repo.save(assignment)
        except Exception:
            await session.rollback()
            raise

    def record_assignment(
        self, executor: Executor, actor_id: int, kind: str, reason: str | None = None
    ) -> None:
        """Stage an assignment event in the same transaction as the change."""
        self.executor_repo.db_session.add(
            TaskActivity(
                task_id=executor.task_id,
                tenant_id=executor.tenant_id,
                actor_id=actor_id,
                kind=kind,
                details={
                    "user_id": executor.user_id,
                    "role": executor.role_in_task,
                    "reason": reason,
                },
            )
        )

    # TODO: описать стратегию выбора ставки из README. Переименовать метод
    async def get_user_hourly_rate(self, task_id: int, user_id: int, tenant_id):
        existing = await self.executor_repo.get_by_task_and_user(
            task_id=task_id,
            user_id=user_id,
            tenant_id=tenant_id,
        )
        return existing.hourly_rate if existing is not None else None

    # TODO: описать стратегию изменения плановых часов из README. Переименовать метод
    async def change_hours_to_task(
        self, tenant_id, dto: OwnerChangeAssigneeHoursRequest
    ):
        existing = await self.executor_repo.get_by_task_and_user(
            task_id=dto.task_id,
            user_id=dto.user_id,
            tenant_id=tenant_id,
            assignment_id=dto.id,
        )
        if not _is_current_assignment(existing, dto.id):
            return None
        existing.hours = dto.hours
        existing.planned = dto.planned if dto.planned is not None else existing.planned
        return await self.executor_repo.save(existing)

    async def get_all_hours(self, task_id: int, tenant_id: int):
        return await self.executor_repo.get_hours_by_all_users(task_id, tenant_id)

    async def get_all_planned_hours(self, task_id: int, tenant_id: int):
        return await self.executor_repo.get_planned_by_all_users(task_id, tenant_id)

    async def add_hours_to_task(
        self,
        tenant_id: int,
        dto: AddHoursToExecutorRequest,
        actor_id: int | None = None,
    ):
        """Save hours and an optional comment in the same transaction."""
        return await self.executor_repo.add_hours(tenant_id, dto, actor_id)

    async def create_executor(
        self, user_id: int, tenant_id: int, dto: CreateExecutorRequest
    ):
        task = await self.executor_repo.get_task_for_update(dto.task_id, tenant_id)
        if task is None:
            raise HTTPException(404, "Task not found")

        existing_user = await self.user_repo.get_by_login(dto.login, tenant_id)
        if not _is_active_assignee(existing_user):
            raise HTTPException(404, "Assignee not found")
        existing = await self.executor_repo.get_by_task_and_user(
            task_id=dto.task_id,
            user_id=existing_user.id,
            tenant_id=tenant_id,
            role_in_task=dto.role_in_task,
            for_update=True,
        )
        if existing is not None and not existing.removed:
            raise HTTPException(409, "User is already assigned to this task")
        if _has_assignment_version_conflict(existing, dto.version):
            raise HTTPException(409, "Assignment version is out of date")
        # Если была soft-deleted запись — реактивируем её, а не создаём дубль
        if existing is not None and existing.removed:
            if existing.role_in_task != dto.role_in_task:
                # если существующий исполнитель удален когда-то с исполнения, то нельзя менять ему роль
                raise HTTPException(
                    409, "Cannot change the role of a historical assignment"
                )
            # TODO: выделить в отдельный метод переназначение
            existing.removed = False
            existing.remove_reason = None
            existing.role_in_task = dto.role_in_task
            self.record_assignment(existing, user_id, "reassigned")
            if existing.hours and dto.hours:
                existing.hours = existing.hours + dto.hours
            elif dto.hours:
                existing.hours = dto.hours
            existing.planned = dto.planned
            # Reactivation retains the historical rate attached to recorded hours.
            return await self.executor_repo.save(existing), existing_user

        existing_roles = list(
            await self.executor_repo.db_session.execute(
                select(Executor.user_id, Executor.role_in_task).where(
                    Executor.task_id == dto.task_id,
                    Executor.tenant_id == tenant_id,
                    Executor.user_id == existing_user.id,
                )
            )
        )
        await require_qualified_roles(
            self.executor_repo.db_session,
            tenant_id,
            # новое назначение
            [(existing_user.id, dto.role_in_task)],
            # существующие назначения у пользователя с id=Executor.user_id
            existing_roles,
        )
        executor = Executor(
            tenant_id=tenant_id,
            task_id=dto.task_id,
            user_id=existing_user.id,
            role_in_task=dto.role_in_task,
            hours=dto.hours,
            planned=dto.planned,
            hourly_rate=await self.project_repo.get_hourly_rate(
                tenant_id, task.project_id, existing_user.id, dto.role_in_task
            ),
            removed=False,
            assigned_by=user_id,  # кто назначил — текущий пользователь
        )
        self.record_assignment(executor, user_id, "assigned")
        refreshed_executor = await self.executor_repo.save(executor)
        return refreshed_executor, existing_user

    # -------- Soft Delete User (removed=True) ------------

    async def remove_user_from_task(
        self,
        tenant_id: int,
        dto: RemoveUserFromTaskRequest,
        actor_id: int,
    ) -> Executor:
        executor = await self.executor_repo.get_by_task_and_user(
            task_id=dto.task_id,
            user_id=dto.user_id,
            tenant_id=tenant_id,
            assignment_id=dto.assignment_id,
            for_update=True,
        )
        if executor is None or executor.removed:
            raise HTTPException(404, "Active assignment not found")

        executor.removed = True
        executor.remove_reason = dto.remove_reason
        self.record_assignment(executor, actor_id, "removed", dto.remove_reason)
        return await self.executor_repo.save(executor)

    # --------- Reassigned User (removed=False) ----------
    async def reassign_user_to_task(
        self,
        tenant_id: int,
        dto: ReassignedUserTaskRequest,
        actor_id: int,
    ) -> Executor:
        executor = await self.executor_repo.get_by_task_and_user(
            task_id=dto.task_id,
            user_id=dto.user_id,
            tenant_id=tenant_id,
            assignment_id=dto.assignment_id,
            for_update=True,
        )
        if executor is None:
            raise HTTPException(404, "Assignment not found")
        if not executor.removed:
            raise HTTPException(409, "User is already active on this task")

        user = await self.user_repo.get_by_id(dto.user_id)
        if not _is_assignee_in_tenant(user, tenant_id):
            raise HTTPException(404, "Assignee not found")

        executor.removed = False
        executor.reassigned_reason = dto.reassigned_reason
        self.record_assignment(executor, actor_id, "reassigned", dto.reassigned_reason)
        return await self.executor_repo.save(executor)

    async def get_executors(self, user: User, only_active=True):
        return await self.executor_repo.get_all_executors(user, only_active)


def get_executor_service(
    executor_repo: ExecutorRepoDeps,
    user_repo: UserRepoDeps,
    project_repo: ProjectRepositoryDeps,
):
    return ExecutorService(executor_repo, user_repo, project_repo)


async def get_assignment_hours_response(
    service: ExecutorService,
    executor: Executor,
    task_id: int,
    user_id: int,
    tenant_id: int,
) -> AddHoursToExecutorResponse:
    """Return assignment and task totals within the caller's tenant scope."""
    hourly_rate = executor.hourly_rate
    all_hours = await service.get_all_hours(executor.task_id, tenant_id=tenant_id)
    all_planned = await service.get_all_planned_hours(
        executor.task_id, tenant_id=tenant_id
    )
    return AddHoursToExecutorResponse(
        id=executor.id,
        user_id=executor.user_id,
        user_hours=executor.hours,
        user_planned=executor.planned,
        hourly_rate=hourly_rate,
        all_hours=all_hours,
        all_planned=all_planned,
    )


ExecutorServiceDeps = Annotated[ExecutorService, Depends(get_executor_service)]
