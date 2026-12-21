from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, TypeGuard

from fastapi import Depends, HTTPException

from app.executor.models import Executor, TaskAssignmentHistory
from app.executor.repository import ExecutorRepoDeps, QualificationRepoDeps
from app.executor.schema import (
    AddHoursToExecutorRequest,
    AddHoursToExecutorResponse,
    CreateExecutorRequest,
    OwnerChangeAssigneeHoursRequest,
    ReassignedUserTaskRequest,
    RemoveUserFromTaskRequest,
    TaskActivityKind,
)
from app.overtime.repository import replace_work_hours
from app.overtime.schema import AssignmentScheduleRequest
from app.overtime.service import mark_overtime_estimates
from app.project.repository import ProjectRepositoryDeps
from app.task.access import require_qualified_roles
from app.task.models import TaskActivity
from app.user.models import TenantRole, User
from app.user.repository import UserRepoDeps

MAX_HOURS_PER_ENTRY = Decimal(24)
MAX_ASSIGNMENT_HOURS = Decimal("9999.99")


def _is_assignable_user(user: User | None) -> TypeGuard[User]:
    if user is None:
        return False
    return user.is_active and user.role in (TenantRole.OWNER, TenantRole.TEAM)


def _is_current_assignment(
    executor: Executor | None, assignment_id: int
) -> TypeGuard[Executor]:
    if executor is None:
        return False
    return executor.id == assignment_id and not executor.removed


def _is_current_active_assignment(executor: Executor | None) -> TypeGuard[Executor]:
    if executor is None:
        return False
    if executor.removed:
        return False
    return executor.is_active


def _is_stale_assignment_version(
    executor: Executor | None, version: int | None
) -> bool:
    if executor is None:
        return False
    if version is None:
        return False
    return executor.version != version


def _hours_entry_assignment_id(details: dict) -> int | None:
    value = details.get("assignment_id")
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _needs_overtime_recalculation(
    local_started_at: datetime | None, details: dict
) -> bool:
    return local_started_at is not None or bool(details.get("local_started_at"))


def _is_valid_hours_assignment(
    assignment: Executor | None, entry: TaskActivity | None
) -> TypeGuard[Executor]:
    if assignment is None:
        return False
    if entry is None:
        return False
    if assignment.removed or not assignment.is_active:
        return False
    return _hours_entry_assignment_id(entry.details) == assignment.id


def _is_assignee_in_tenant(user: User | None, tenant_id: int) -> TypeGuard[User]:
    if not _is_assignable_user(user):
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
        if not _is_current_active_assignment(assignment):
            raise HTTPException(404, "Active assignment not found")
        task = await self.executor_repo.get_task_for_update(dto.task_id, tenant_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        if task.project_id is None:
            raise HTTPException(409, "Project work schedule requires a project task")
        try:
            await replace_work_hours(
                self.executor_repo.db_session,
                dto.user_id,
                dto.work_schedule,
                task.project_id,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        await self.executor_repo.save(assignment)

    def __init__(
        self,
        executor_repo: ExecutorRepoDeps,
        qualification_repo: QualificationRepoDeps,
        user_repo: UserRepoDeps,
        project_repo: ProjectRepositoryDeps,
    ):
        self.executor_repo = executor_repo
        self.qualification_repo = qualification_repo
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
            entry = await repo.get_hours_entry(
                event_id, task_id, user.tenant_id, for_update=True
            )
            if entry is None:
                raise HTTPException(404, "Hours entry not found")
            if entry.details.get("user_id") != user.id:
                raise HTTPException(403, "Cannot correct another assignee's hours")
            if _needs_overtime_recalculation(local_started_at, entry.details):
                entry = await self._lock_and_reload_hours_entry(
                    repo, event_id, task_id, user
                )
            assignment = await repo.get_by_task_and_user(
                task_id,
                user.id,
                user.tenant_id,
                for_update=True,
                assignment_id=entry.details.get("assignment_id"),
            )
            if not _is_valid_hours_assignment(assignment, entry):
                raise HTTPException(404, "Active assignment not found")
            if not entry.details.get("edit_allowed"):
                raise HTTPException(403, "Owner approval required")
            previous = Decimal(entry.details.get("hours", "0"))
            previous_start = entry.details.get("local_started_at")
            corrected_start = (
                local_started_at.isoformat()
                if local_started_at is not None
                else previous_start
            )
            if corrected_start and hours > MAX_HOURS_PER_ENTRY:
                raise HTTPException(422, "A work entry cannot exceed 24 hours")
            total = (assignment.hours or Decimal(0)) + hours - previous
            if total < 0 or total > MAX_ASSIGNMENT_HOURS:
                raise HTTPException(409, "Correction conflicts with assignment total")
            assignment.hours = total
            entry.details = {
                **entry.details,
                "hours": str(hours),
                **({"local_started_at": corrected_start} if corrected_start else {}),
                "edit_allowed": False,
            }
            if corrected_start and entry.details.get("work_hours_id"):
                await repo.correct_time_entry(
                    entry.id,
                    user.id,
                    datetime.fromisoformat(corrected_start),
                    hours,
                    entry.details["work_schedule"],
                    assignment,
                    user.id,
                )
            session.add(
                TaskActivity(
                    task_id=task_id,
                    tenant_id=user.tenant_id,
                    actor_id=user.id,
                    kind=TaskActivityKind.HOURS_CORRECTED.value,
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
                            else {}
                        ),
                        "approved_by": entry.details.get("approved_by"),
                    },
                )
            )
            if entry.details.get("local_started_at"):
                await self._recalculate_overtime(repo, user)
            await repo.save(assignment)
        except Exception:
            await session.rollback()
            raise

    async def _reload_hours_entry_after_lock(
        self, repo, event_id: int, task_id: int, tenant_id: int
    ) -> TaskActivity:
        entry = await repo.get_hours_entry(
            event_id, task_id, tenant_id, for_update=True
        )
        if entry is None:
            raise HTTPException(404, "Hours entry not found")
        return entry

    async def _lock_and_reload_hours_entry(
        self, repo, event_id: int, task_id: int, user: User
    ) -> TaskActivity:
        await repo.lock_work_tasks(user.tenant_id, user.id)
        return await self._reload_hours_entry_after_lock(
            repo, event_id, task_id, user.tenant_id
        )

    async def _recalculate_overtime(self, repo, user: User) -> None:
        await repo.db_session.flush()
        await mark_overtime_estimates(repo, user.id, user.tenant_id, user.id)

    async def record_assignment(
        self, executor: Executor, actor_id: int, kind: str, reason: str | None = None
    ) -> None:
        """Persist the append-only assignment event in the same transaction."""
        session = self.executor_repo.db_session
        session.add(executor)
        await session.flush()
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
        task = executor.task
        session.add(
            TaskAssignmentHistory(
                task_assignment_id=executor.id,
                project_executor_id=executor.project_executor_id,
                executor_id=executor.project_executor_id,
                project_executor_rate_id=executor.project_executor_rate_id,
                project_id=task.project_id if task is not None else None,
                user_id=executor.user_id,
                tenant_id=executor.tenant_id,
                task_id=executor.task_id,
                event_at=datetime.now(UTC),
                reason=reason,
                event_by=actor_id,
                role=executor.role_in_task,
                event_type=kind,
                hourly_rate=executor.hourly_rate,
            )
        )

    async def resolve_hourly_rate(
        self,
        task_id: int,
        user_id: int,
        tenant_id: int,
        assignment_id: int | None = None,
        role_in_task: str | None = None,
    ) -> int | None:
        """Return the stored rate for a specific assignment or role."""
        existing = await self.executor_repo.get_by_task_and_user(
            task_id=task_id,
            user_id=user_id,
            tenant_id=tenant_id,
            assignment_id=assignment_id,
            role_in_task=role_in_task,
        )
        return existing.hourly_rate if existing is not None else None

    async def update_planned_hours(
        self, tenant_id: int, dto: OwnerChangeAssigneeHoursRequest
    ) -> Executor | None:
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
        if not _is_assignable_user(existing_user):
            raise HTTPException(404, "Assignee not found")
        existing = await self.executor_repo.get_by_task_and_user(
            task_id=dto.task_id,
            user_id=existing_user.id,
            tenant_id=tenant_id,
            role_in_task=dto.role_in_task,
            for_update=True,
            active_only=True,
        )
        if existing is not None:
            raise HTTPException(409, "User is already assigned to this task")
        if _is_stale_assignment_version(existing, dto.version):
            raise HTTPException(409, "Assignment version is out of date")
        existing_roles = await self.executor_repo.get_user_roles_on_task(
            dto.task_id, tenant_id, existing_user.id
        )
        assignments = [(existing_user.id, dto.role_in_task)]
        qualified = await self.qualification_repo.get_qualified_roles(
            tenant_id, {existing_user.id}
        )
        require_qualified_roles(
            assignments,
            qualified,
            existing_roles,
        )
        project_executor = None
        project_executor_rate = None
        if task.project_id is not None:
            project_executor = await self.project_repo.get_project_executor(
                tenant_id, task.project_id, existing_user.id
            )
            if project_executor is None:
                raise HTTPException(409, "Add the user to the project before assignment")
            try:
                project_executor_rate = (
                    await self.project_repo.get_or_create_project_executor_rate(
                        tenant_id,
                        task.project_id,
                        project_executor,
                        dto.role_in_task,
                        dto.hourly_rate,
                    )
                )
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
        hourly_rate = dto.hourly_rate
        if project_executor_rate is not None:
            hourly_rate = project_executor_rate.hourly_rate
        elif hourly_rate is None:
            hourly_rate = await self.project_repo.get_hourly_rate(
                tenant_id, task.project_id, existing_user.id, dto.role_in_task
            )
        executor = Executor(
            tenant_id=tenant_id,
            task_id=dto.task_id,
            user_id=existing_user.id,
            role_in_task=dto.role_in_task,
            hours=dto.hours,
            planned=dto.planned,
            hourly_rate=hourly_rate,
            removed=False,
            assigned_by=user_id,  # кто назначил — текущий пользователь
        )
        executor.project_executor_id = project_executor.id if project_executor else None
        executor.project_executor_rate_id = (
            project_executor_rate.id if project_executor_rate else None
        )
        executor.task = task
        await self.record_assignment(executor, user_id, "assigned")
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
        executor.is_active = False
        executor.remove_reason = dto.remove_reason
        await self.record_assignment(executor, actor_id, "removed", dto.remove_reason)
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

        await self._ensure_assignment_role_is_qualified(
            tenant_id, user, executor.role_in_task
        )

        task = await self.executor_repo.get_task_for_update(dto.task_id, tenant_id)
        if task is None:
            raise HTTPException(404, "Task not found")
        project_executor_id = executor.project_executor_id
        project_executor_rate_id = executor.project_executor_rate_id
        if task.project_id is not None:
            project_executor = await self.project_repo.get_project_executor(
                tenant_id, task.project_id, user.id
            )
            if project_executor is None:
                raise HTTPException(409, "Add the user to the project before assignment")
            project_executor_id = project_executor.id
        replacement = Executor(
            tenant_id=tenant_id,
            task_id=task.id,
            user_id=user.id,
            role_in_task=executor.role_in_task,
            planned=executor.planned,
            hourly_rate=executor.hourly_rate,
            assigned_by=actor_id,
            is_active=True,
            removed=False,
            reassigned_reason=dto.reassigned_reason,
        )
        replacement.project_executor_id = project_executor_id
        replacement.project_executor_rate_id = project_executor_rate_id
        replacement.task = task
        await self.record_assignment(
            replacement, actor_id, "reassigned", dto.reassigned_reason
        )
        return await self.executor_repo.save(replacement)

    async def _ensure_assignment_role_is_qualified(
        self, tenant_id: int, user: User, role: str
    ) -> None:
        qualified = await self.qualification_repo.get_qualified_roles(
            tenant_id, {user.id}
        )
        require_qualified_roles([(user.id, role)], qualified)

    async def get_executors(self, user: User, only_active=True):
        return await self.executor_repo.get_all_executors(user, only_active)


def get_executor_service(
    executor_repo: ExecutorRepoDeps,
    qualification_repo: QualificationRepoDeps,
    user_repo: UserRepoDeps,
    project_repo: ProjectRepositoryDeps,
):
    return ExecutorService(executor_repo, qualification_repo, user_repo, project_repo)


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
