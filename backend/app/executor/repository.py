from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import selectinload, with_loader_criteria
from sqlalchemy.orm.exc import StaleDataError

from app.executor.models import Executor
from app.executor.schema import AddHoursToExecutorRequest, TaskActivityKind
from app.github_label.models import GithubLabel
from app.overtime.schema import WorkSchedule
from app.overtime.service import mark_overtime_estimates
from app.shared.db import DbSessionDeps
from app.task.access import task_scope
from app.task.models import Task, TaskActivity
from app.user.models import TenantRole, User, UserQualification


class QualificationRepository:
    """Load normalized role qualifications for users within a tenant."""

    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def get_qualified_roles(
        self, tenant_id: int, user_ids: set[int]
    ) -> dict[int, set[str]]:
        """Return found users and their roles, including empty sets for unqualified users."""
        if not user_ids:
            return {}
        rows = await self.db_session.execute(
            select(User.id, UserQualification.role)
            .outerjoin(UserQualification, UserQualification.user_id == User.id)
            .where(User.tenant_id == tenant_id, User.id.in_(user_ids))
        )
        qualified: dict[int, set[str]] = {}
        for user_id, role in rows:
            qualified.setdefault(user_id, set())
            if role is not None:
                qualified[user_id].add(role)
        return qualified

class ExecutorRepository:
    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def get_user_roles_on_task(
        self, task_id: int, tenant_id: int, user_id: int
    ) -> list[tuple[int, str]]:
        """Return active and historical role pairs for one tenant-scoped user and task."""
        rows = await self.db_session.execute(
            select(Executor.user_id, Executor.role_in_task).where(
                Executor.task_id == task_id,
                Executor.tenant_id == tenant_id,
                Executor.user_id == user_id,
            )
        )
        return [(user_id, role) for user_id, role in rows]

    async def get_task_for_update(self, task_id: int, tenant_id: int) -> Task | None:
        """Lock and return a task in the specified tenant, or None when absent."""
        stmt = (
            select(Task)
            .where(Task.id == task_id, Task.tenant_id == tenant_id)
            # TODO(docs): записать зачем нужен здесь with_for_update
            .with_for_update()
        )
        return await self.db_session.scalar(stmt)

    # TODO(docs): почему делать так лучше
    async def save(self, assigned: Executor) -> Executor:
        self.db_session.add(assigned)
        try:
            await self.db_session.commit()
        except StaleDataError as exc:
            await self.db_session.rollback()
            raise HTTPException(409, "Assignment version is out of date") from exc
        await self.db_session.refresh(assigned)
        return assigned

    async def add_hours(
        self,
        tenant_id: int,
        dto: AddHoursToExecutorRequest,
        actor_id: int | None = None,
    ) -> Executor:
        if dto.local_started_at is not None and actor_id is not None:
            # TODO: описать что значит это условие
            await self.lock_work_tasks(tenant_id, dto.user_id)
        hours = dto.today_hours_to_add.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        stmt = (
            update(Executor)
            .where(
                Executor.id == dto.id,
                Executor.task_id == dto.task_id,
                Executor.user_id == dto.user_id,
                Executor.tenant_id == tenant_id,
                Executor.removed.is_(False),
                Executor.is_active.is_(True),
                # TODO: зачем использовать это условие
                Executor.user.has(User.tenant_id == tenant_id),
            )
            .values(
                hours=func.coalesce(Executor.hours, 0) + hours,
                version=Executor.version + 1,
            )
            .returning(Executor)
            # TODO(docs): что это значит
            .execution_options(populate_existing=True, synchronize_session=False)
        )
        result = await self.db_session.execute(stmt)
        assigned = result.scalar_one_or_none()
        if assigned is None:
            await self.db_session.rollback()
            raise HTTPException(404, "Active assignment not found")

        if actor_id is not None:
            # если есть исполнитель, изменивший часы
            local_details = {}
            if dto.local_started_at is not None:
                # если исполнитель заполнил дату начала работы
                specialist = await self.db_session.scalar(
                    select(User).where(
                        User.id == dto.user_id, User.tenant_id == tenant_id
                    )
                )
                schedule = WorkSchedule.model_validate(
                    assigned.work_schedule or specialist.work_schedule or {}
                )
                local_details = {
                    "local_started_at": dto.local_started_at.isoformat(),
                    "work_schedule": schedule.model_dump(mode="json"),
                    "hourly_rate": assigned.hourly_rate,
                }
            # если исполнитель добавил часы и необязательно, что указал дату и время начала
            self.db_session.add(
                TaskActivity(
                    task_id=dto.task_id,
                    tenant_id=tenant_id,
                    actor_id=actor_id,
                    # TODO: добавить в доку kind="hours_added"
                    kind=TaskActivityKind.HOURS_ADDED.value,
                    details={
                        "assignment_id": assigned.id,
                        "user_id": dto.user_id,
                        "hours": str(hours),
                        "edit_allowed": False,
                        **local_details,
                    },
                )
            )
        if dto.comment and dto.comment.strip():
            # добавляем необязательный коммент к часам
            self.db_session.add(
                TaskActivity(
                    task_id=dto.task_id,
                    tenant_id=tenant_id,
                    actor_id=actor_id,
                    # TODO: добавить в доку kind="comment"
                    kind="comment",
                    details={"text": dto.comment.strip()},
                )
            )
        if dto.local_started_at is not None and actor_id is not None:
            # TODO: описать что значит это условие
            await self.db_session.flush()
            await mark_overtime_estimates(self, dto.user_id, tenant_id, actor_id)
        await self.db_session.commit()
        await self.db_session.refresh(assigned)
        return assigned

    async def get_work_entries(self, tenant_id: int, user_id: int) -> list[dict]:
        """Load this specialist's tenant-scoped entries across tasks for daily accounting."""
        events = await self.db_session.scalars(
            select(TaskActivity).where(
                TaskActivity.tenant_id == tenant_id,
                TaskActivity.kind == "hours_added",
                TaskActivity.details["user_id"].as_integer() == user_id,
            )
        )
        return [{**event.details, "id": event.id} for event in events]

    async def lock_work_tasks(self, tenant_id: int, user_id: int) -> None:
        """Lock a specialist's current tasks in ID order before changing dated work entries."""
        await self.db_session.execute(
            select(Task.id)
            .join(Executor, Executor.task_id == Task.id)
            .where(
                Task.tenant_id == tenant_id,
                Executor.tenant_id == tenant_id,
                Executor.user_id == user_id,
                Executor.removed.is_(False),
                Executor.is_active.is_(True),
            )
            .order_by(Task.id)
            .with_for_update(of=Task)
        )

    async def get_work_assignments(
        self, tenant_id: int, user_id: int
    ) -> list[Executor]:
        """Return active internal assignments eligible for automatic estimate marking."""
        return list(
            await self.db_session.scalars(
                select(Executor)
                .join(User, User.id == Executor.user_id)
                .join(Task, Task.id == Executor.task_id)
                .where(
                    Executor.tenant_id == tenant_id,
                    Executor.user_id == user_id,
                    Executor.removed.is_(False),
                    Executor.is_active.is_(True),
                    User.tenant_id == tenant_id,
                    User.is_active.is_(True),
                    User.role.in_([TenantRole.OWNER, TenantRole.TEAM]),
                    Task.tenant_id == tenant_id,
                    or_(
                        # TODO(test): то есть проекта может и не быть для задачи
                        Task.project_id.is_(None),
                        Task.project.has(tenant_id=tenant_id),
                    ),
                )
                .order_by(Executor.task_id)
            )
        )

    async def record_overtime_estimation(
        self, task_id: int, tenant_id: int, actor_id: int, user_id: int, hours: Decimal
    ) -> None:
        """Mark a locked tenant task and record the overtime reason once, without committing."""
        task = await self.get_task_for_update(task_id, tenant_id)
        if task is None:
            return
        existing = await self.db_session.scalar(
            select(TaskActivity.id)
            .where(
                TaskActivity.task_id == task_id,
                TaskActivity.tenant_id == tenant_id,
                # TODO: добавить в доку kind="estimation_failed"
                TaskActivity.kind == "estimation_failed",
                TaskActivity.details["source"].as_string() == "overtime",
            )
            .limit(1)
        )
        if not task.estimation_failed:
            # фиксировать изменения по переработкам первого исполнителя задачи. Далее - только уведомления без изменения версии задачи
            task.estimation_failed = True
            task.version += 1
            task.updated_at = datetime.now(UTC)
        if existing is None:
            self.db_session.add(
                TaskActivity(
                    task_id=task_id,
                    tenant_id=tenant_id,
                    actor_id=actor_id,
                    kind="estimation_failed",
                    details={
                        "source": "overtime",
                        "reason": "Переработка",
                        "user_id": user_id,
                        "hours": str(hours.quantize(Decimal("0.01"))),
                    },
                )
            )

    async def get_hours_entry(
        self, event_id: int, task_id: int, tenant_id: int, *, for_update: bool = False
    ) -> TaskActivity | None:
        """Return a tenant-scoped hours entry, optionally locking it for mutation."""
        stmt = select(TaskActivity).where(
            TaskActivity.id == event_id,
            TaskActivity.task_id == task_id,
            TaskActivity.tenant_id == tenant_id,
            TaskActivity.kind == "hours_added",
        )
        if for_update:
            # TODO(docs): здесь запрет мутации?
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return await self.db_session.scalar(stmt)

    async def get_by_task_and_user(
        self,
        task_id: int,
        user_id: int,
        tenant_id: int,
        *,
        for_update: bool = False,
        assignment_id: int | None = None,
        role_in_task: str | None = None,
    ) -> Executor | None:
        stmt = (
            select(Executor)
            # TODO(docs): зачем join?
            .join(Executor.user)
            .where(
                Executor.task_id == task_id,
                Executor.user_id == user_id,
                Executor.tenant_id == tenant_id,
                User.tenant_id == tenant_id,
            )
        )
        if assignment_id is not None:
            stmt = stmt.where(Executor.id == assignment_id)
        if role_in_task is not None:
            stmt = stmt.where(Executor.role_in_task == role_in_task)
        if for_update:
            # TODO(docs): зачем of?
            stmt = stmt.with_for_update(of=Executor)
        result = await self.db_session.execute(stmt)
        # TODO: рефакторинг. Упростить логику
        assignments = list(result.scalars())
        if len(assignments) > 1:
            raise HTTPException(422, "Assignment ID is required for multiple roles")
        return assignments[0] if assignments else None

    # ---------- helpers ----------

    # Preserve every executor's contribution, including removed/inactive assignments.
    async def get_hours_by_all_users(self, task_id: int, tenant_id: int):
        stmt = select(func.sum(Executor.hours)).where(
            Executor.task_id == task_id,
            Executor.tenant_id == tenant_id,
        )
        res = await self.db_session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_planned_by_all_users(self, task_id: int, tenant_id: int):
        stmt = select(func.sum(Executor.planned)).where(
            Executor.task_id == task_id,
            Executor.tenant_id == tenant_id,
        )
        res = await self.db_session.execute(stmt)
        return res.scalar_one_or_none()

    # -------- получение всех исполнителей тенанта --------

    async def get_executors(
        self,
        tenant_id: int,
        only_active: bool = True,
    ) -> list[User]:
        """Уникальные пользователи тенанта, у которых есть назначения."""
        stmt = (
            select(User)
            .join(Executor, Executor.user_id == User.id)
            .where(Executor.tenant_id == tenant_id)
            .distinct()
            .order_by(User.name)
        )
        # TODO: отрефакторить. Вынести в метод
        if only_active:
            stmt = stmt.where(
                Executor.removed.is_(False),
                Executor.is_active.is_(True),
            )
        result = await self.db_session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_executors(
        self,
        user: User,
        only_active: bool = True,
    ) -> list[Executor]:
        """Все назначения тенанта из таблицы executor (со связанным User)."""
        stmt = (
            select(Executor)
            .join(Executor.task)
            .join(Executor.user)
            .where(
                task_scope(user),
                Executor.tenant_id == user.tenant_id,
                User.tenant_id == user.tenant_id,
            )
            .options(
                selectinload(Executor.user),
                selectinload(Executor.task).selectinload(Task.tags),
                # TODO: описать зачем with_loader_criteria
                with_loader_criteria(
                    GithubLabel, GithubLabel.tenant_id == user.tenant_id
                ),
            )
            .order_by(Executor.task_id, Executor.id)
        )
        # TODO: отрефакторить. Вынести в метод
        if only_active:
            stmt = stmt.where(
                Executor.removed.is_(False),
                Executor.is_active.is_(True),
            )
        result = await self.db_session.execute(stmt)
        return list(result.scalars().all())


def get_executor_repository(db_session: DbSessionDeps) -> ExecutorRepository:
    return ExecutorRepository(db_session)


ExecutorRepoDeps = Annotated[ExecutorRepository, Depends(get_executor_repository)]


def get_qualification_repository(db_session: DbSessionDeps) -> QualificationRepository:
    return QualificationRepository(db_session)


QualificationRepoDeps = Annotated[
    QualificationRepository, Depends(get_qualification_repository)
]
