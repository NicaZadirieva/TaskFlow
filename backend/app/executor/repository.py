from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import selectinload, with_loader_criteria
from sqlalchemy.orm.exc import StaleDataError

from app.executor.models import Executor
from app.executor.schema import AddHoursToExecutorRequest
from app.github_label.models import GithubLabel
from app.overtime.schema import WorkSchedule
from app.shared.db import DbSessionDeps
from app.task.access import task_scope
from app.task.models import Task, TaskActivity
from app.user.models import User


class ExecutorRepository:
    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def get_task_for_update(self, task_id: int, tenant_id: int) -> Task | None:
        """Lock and return a task in the specified tenant, or None when absent."""
        stmt = (
            select(Task)
            .where(Task.id == task_id, Task.tenant_id == tenant_id)
            .with_for_update()
        )
        return await self.db_session.scalar(stmt)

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
                Executor.user.has(User.tenant_id == tenant_id),
            )
            .values(
                hours=func.coalesce(Executor.hours, 0) + hours,
                version=Executor.version + 1,
            )
            .returning(Executor)
            .execution_options(populate_existing=True, synchronize_session=False)
        )
        result = await self.db_session.execute(stmt)
        assigned = result.scalar_one_or_none()
        if assigned is None:
            await self.db_session.rollback()
            raise HTTPException(404, "Active assignment not found")
        if actor_id is not None:
            local_details = {}
            if dto.local_started_at is not None:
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
            self.db_session.add(
                TaskActivity(
                    task_id=dto.task_id,
                    tenant_id=tenant_id,
                    actor_id=actor_id,
                    kind="hours_added",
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
            self.db_session.add(
                TaskActivity(
                    task_id=dto.task_id,
                    tenant_id=tenant_id,
                    actor_id=actor_id,
                    kind="comment",
                    details={"text": dto.comment.strip()},
                )
            )
        await self.db_session.commit()
        await self.db_session.refresh(assigned)
        return assigned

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
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return await self.db_session.scalar(stmt)

    async def get_by_task_and_user(
        self,
        task_id: int,
        user_id: int,
        tenant_id: int,
        *,
        for_update: bool = False,
    ) -> Executor | None:
        stmt = (
            select(Executor)
            .join(Executor.user)
            .where(
                Executor.task_id == task_id,
                Executor.user_id == user_id,
                Executor.tenant_id == tenant_id,
                User.tenant_id == tenant_id,
            )
        )
        if for_update:
            stmt = stmt.with_for_update(of=Executor)
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none()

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
                with_loader_criteria(
                    GithubLabel, GithubLabel.tenant_id == user.tenant_id
                ),
            )
            .order_by(Executor.task_id, Executor.id)
        )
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
