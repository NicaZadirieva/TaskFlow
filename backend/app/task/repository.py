from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Select, and_, case, cast, exists, func, literal, or_, select
from sqlalchemy.orm import aliased, selectinload, with_loader_criteria
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.types import Numeric

from app.executor.models import Executor
from app.github_label.models import GithubLabel
from app.knowledge.repository import get_missing_knowledge_counts
from app.overtime.models import WorkOvertime
from app.overtime.repository import (
    get_overtime_statistics,
    get_project_overtime_rule,
    get_project_overtime_warnings,
)
from app.project.models import Project
from app.shared.db import DbSessionDeps
from app.task.access import task_scope
from app.task.models import Priority, Status, Task, TaskActivity
from app.task.schema import SortOrder, TaskDeadline, TaskFilters
from app.tenant.models import Tenant
from app.user.models import TenantRole, User


class TaskRepository:
    async def project_assignment_history(self, user: User, project_id: int):
        """Load assignment events for visible project tasks within the caller's tenant."""
        assignee = aliased(User)
        stmt = (
            select(TaskActivity, Task.title, assignee.name, User.name)
            .join(Task, Task.id == TaskActivity.task_id)
            .join(User, User.id == TaskActivity.actor_id)
            .outerjoin(
                assignee,
                and_(
                    assignee.id == TaskActivity.details["user_id"].as_integer(),
                    assignee.tenant_id == user.tenant_id,
                ),
            )
            .where(
                task_scope(user),
                Task.project_id == project_id,
                TaskActivity.tenant_id == user.tenant_id,
                User.tenant_id == user.tenant_id,
                TaskActivity.kind.in_(["assigned", "reassigned", "removed"]),
            )
            .order_by(TaskActivity.created_at, TaskActivity.id)
        )
        return (await self.db_session.execute(stmt)).all()

    async def get_knowledge_risk_threshold(self, user: User) -> int:
        """Read the current tenant's configured high-risk threshold."""
        return await self.db_session.scalar(
            select(Tenant.knowledge_risk_threshold).where(Tenant.id == user.tenant_id)
        )

    async def get_tenant_timezone(self, user: User) -> str:
        """Return the tenant timezone, falling back for legacy unset values."""
        return (
            await self.db_session.scalar(
                select(Tenant.timezone).where(Tenant.id == user.tenant_id)
            )
            or "Europe/Moscow"
        )

    async def get_missing_knowledge_counts(self, user: User, task_ids: list[int]):
        """Load current knowledge gaps in a single query for visible tasks."""
        return await get_missing_knowledge_counts(self.db_session, user, task_ids)

    async def get_overtime_warnings(self, user: User):
        """Load project overtime warnings within the caller's tenant and visible tasks."""
        return await get_project_overtime_warnings(self.db_session, user)

    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def get_deadline_warnings(self, user: User):
        """Return every visible task scheduled after its tenant project's deadline."""
        stmt = (
            select(
                Task.id.label("task_id"),
                Task.title,
                Task.due_date,
                Project.id.label("project_id"),
                Project.name.label("project_name"),
                Project.deadline.label("project_deadline"),
            )
            .join(
                Project,
                and_(
                    Project.id == Task.project_id, Project.tenant_id == Task.tenant_id
                ),
            )
            .where(task_scope(user), Task.due_date > Project.deadline)
            .where(Task.status != Status.DONE)
            .order_by(Project.id, Task.due_date, Task.id)
        )
        return (await self.db_session.execute(stmt)).mappings().all()

    async def get_planned_hours_candidates(self, user: User):
        """Load visible unfinished tasks with a deadline and a positive manager estimate."""
        actual_hours = (
            select(func.coalesce(func.sum(Executor.hours), 0))
            .where(Executor.task_id == Task.id, Executor.tenant_id == user.tenant_id)
            .correlate(Task)
            .scalar_subquery()
        )
        stmt = (
            select(
                Task.id.label("task_id"),
                Task.title,
                Task.project_id,
                Task.due_date,
                Task.estimated_hours,
                actual_hours.label("actual_hours"),
            )
            .where(
                task_scope(user),
                Task.status != Status.DONE,
                Task.due_date.is_not(None),
                Task.estimated_hours > 0,
            )
            .order_by(Task.due_date, Task.id)
        )
        return (await self.db_session.execute(stmt)).mappings().all()

    async def get_statistics(
        self, user: User, now: datetime, project_id: int | None = None
    ):
        """Aggregate visible tasks in the selected project, retaining historical costs."""
        overtime_uplifts = (
            select(
                WorkOvertime.assignment_id,
                func.sum(
                    WorkOvertime.overtime_cost
                    - WorkOvertime.overtime_hours
                    * func.coalesce(Executor.hourly_rate, 0)
                ).label("amount"),
            )
            .join(Executor, Executor.id == WorkOvertime.assignment_id)
            .where(
                WorkOvertime.tenant_id == user.tenant_id,
                WorkOvertime.is_actual.is_(True),
            )
            .group_by(WorkOvertime.assignment_id)
            .subquery()
        )
        actuals = (
            select(
                Executor.task_id,
                func.sum(Executor.hours).label("hours"),
                func.sum(
                    Executor.hours * func.coalesce(Executor.hourly_rate, 0)
                    + func.coalesce(overtime_uplifts.c.amount, 0)
                ).label("budget"),
            )
            .where(Executor.tenant_id == user.tenant_id)
            .outerjoin(
                overtime_uplifts,
                overtime_uplifts.c.assignment_id == Executor.id,
            )
            .group_by(Executor.task_id)
            .subquery()
        )
        scope = task_scope(user)
        if project_id is not None:
            scope = and_(scope, Task.project_id == project_id)
        unfinished = Task.status != Status.DONE
        stmt = (
            select(
                func.count(Task.id)
                .filter(
                    unfinished, Task.priority.in_([Priority.HIGH, Priority.CRITICAL])
                )
                .label("urgent_tasks"),
                func.count(Task.id)
                .filter(unfinished, Task.due_date < now)
                .label("overdue_tasks"),
                func.coalesce(func.sum(Task.estimated_budget), 0).label(
                    "estimated_budget"
                ),
                func.coalesce(func.sum(actuals.c.budget), 0).label("actual_budget"),
                func.coalesce(func.sum(Task.estimated_hours), 0).label(
                    "estimated_hours"
                ),
                func.coalesce(func.sum(actuals.c.hours), 0).label("actual_hours"),
            )
            .select_from(Task)
            .outerjoin(actuals, actuals.c.task_id == Task.id)
            .where(scope)
        )
        result = dict((await self.db_session.execute(stmt)).mappings().one())
        selections = await self.db_session.execute(
            select(
                Task.id,
                Task.priority.in_([Priority.HIGH, Priority.CRITICAL]).label("urgent"),
                (Task.due_date < now).label("overdue"),
            )
            .where(scope, unfinished)
            .order_by(Task.id)
        )
        rows = selections.all()
        result["urgent_task_ids"] = [row.id for row in rows if row.urgent]
        result["overdue_task_ids"] = [row.id for row in rows if row.overdue]
        result["overtime"] = await get_overtime_statistics(
            self.db_session, user, project_id
        )
        result["overtime_rule"] = await get_project_overtime_rule(
            self.db_session, user, project_id
        )
        return result

    async def list_activity(self, task_id: int, user: User):
        """Return chronological events scoped to a visible task and tenant."""
        stmt = (
            select(TaskActivity, User.name)
            .join(Task, Task.id == TaskActivity.task_id)
            .join(User, User.id == TaskActivity.actor_id)
            .where(
                task_scope(user),
                Task.id == task_id,
                TaskActivity.tenant_id == user.tenant_id,
                User.tenant_id == user.tenant_id,
            )
            .order_by(TaskActivity.created_at, TaskActivity.id)
        )
        return (await self.db_session.execute(stmt)).all()

    # ---------- write ----------

    async def save(self, task: Task, *, commit: bool = True) -> Task:
        if task.version:
            task.version += 1
        if commit:
            return await self._commit_task(task)
        return await self._flush_task(task)

    async def _commit_task(self, task: Task) -> Task:
        self.db_session.add(task)
        await self.db_session.commit()
        await self.db_session.refresh(task)
        return task

    async def _flush_task(self, task: Task) -> Task:
        self.db_session.add(task)
        await self.db_session.flush()
        return task

    # ---------- helpers ----------

    async def get_estimate_candidates(self, tenant_id: int) -> list[User]:
        """Return active internal users eligible for assignment in this tenant."""
        stmt = (
            select(User)
            .where(
                User.tenant_id == tenant_id,
                User.is_active.is_(True),
                User.role.in_([TenantRole.OWNER, TenantRole.TEAM]),
            )
            .order_by(User.id)
        )
        return list(await self.db_session.scalars(stmt))

    @staticmethod
    def _deadline_condition(
        deadline: TaskDeadline, boundaries: dict[str, datetime]
    ) -> ColumnElement[bool] | None:
        if deadline == TaskDeadline.overdue:
            return and_(
                Task.due_date.is_not(None),
                Task.due_date < boundaries["today"],
                Task.status != Status.DONE,
            )
        if deadline == TaskDeadline.today:
            return and_(
                Task.due_date.is_not(None),
                Task.due_date >= boundaries["today"],
                Task.due_date < boundaries["tomorrow"],
            )
        if deadline == TaskDeadline.this_week:
            return and_(
                Task.due_date.is_not(None),
                Task.due_date >= boundaries["tomorrow"],
                Task.due_date < boundaries["five_days"],
            )
        if deadline == TaskDeadline.next_week:
            return and_(
                Task.due_date.is_not(None),
                Task.due_date >= boundaries["eight_days"],
            )
        if deadline == TaskDeadline.done:
            return Task.status == Status.DONE
        return None

    @classmethod
    def _deadline_conditions(
        cls, deadlines: list[TaskDeadline]
    ) -> list[ColumnElement[bool]]:
        """OR-условия по Task.due_date / Task.status.

        Границы — календарные, полуинтервалы [start, end).
        Сравнение в naive UTC — совместимо с DateTime без timezone=True.
        """
        now = datetime.now(UTC).replace(tzinfo=None)

        start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_of_tomorrow = start_of_today + timedelta(days=1)
        start_in_5_days = start_of_today + timedelta(days=5)
        start_in_8_days = start_of_today + timedelta(days=8)

        boundaries: dict[str, datetime] = {
            "today": start_of_today,
            "tomorrow": start_of_tomorrow,
            "five_days": start_in_5_days,
            "eight_days": start_in_8_days,
        }
        conditions = []
        for deadline in deadlines:
            condition = cls._deadline_condition(deadline, boundaries)
            if condition is not None:
                conditions.append(condition)
        return conditions

    def _apply_filters(
        self,
        stmt: Select,
        f: TaskFilters,
        user_ids: list[int] | None = None,
    ) -> Select:
        if f.ids is not None:
            stmt = stmt.where(Task.id.in_(f.ids))

        if f.q.strip():
            stmt = self._apply_text_filter(stmt, f.q.strip())

        if f.priority:
            stmt = stmt.where(Task.priority.in_(f.priority))

        if f.status:
            stmt = stmt.where(Task.status.in_(f.status))

        if f.deadline:
            stmt = stmt.where(or_(*self._deadline_conditions(f.deadline)))

        if f.tag_ids:
            stmt = stmt.where(Task.tags.any(GithubLabel.id.in_(f.tag_ids)))

        if user_ids:
            stmt = stmt.where(
                exists().where(
                    Executor.task_id == Task.id,
                    Executor.tenant_id == Task.tenant_id,
                    Executor.user_id.in_(user_ids),
                    Executor.removed.is_(False),
                    Executor.is_active.is_(True),
                )
            )

        return stmt

    @staticmethod
    def _apply_text_filter(stmt: Select, query: str) -> Select:
        return stmt.where(
            or_(
                Task.title.icontains(query, autoescape=True),
                Task.description.icontains(query, autoescape=True),
            )
        )

    @staticmethod
    def _apply_sort_and_pagination(stmt: Select, f: TaskFilters) -> Select:
        sort_col = getattr(Task, f.sort_by.value)
        order = sort_col.desc() if f.sort_order == SortOrder.desc else sort_col.asc()
        return stmt.order_by(order, Task.id.asc()).limit(f.limit).offset(f.offset)

    # ---------- executors aggregation ----------

    @staticmethod
    def calculate_executor_totals(
        executors: list[Executor],
    ) -> tuple[Decimal, Decimal, Decimal, Decimal]:
        """In-memory агрегат по уже загруженным исполнителям.

        Возвращает кортеж:
          (planned_hours, actual_hours, planned_budget, actual_budget)

        Снятые и неактивные исполнители сохраняют вклад в план и факт.
        Если у исполнителя не задан hourly_rate, его часы попадают
        в *_hours, но вклад в *_budget = 0.
        """
        zero = Decimal(0)
        planned_hours = zero
        actual_hours = zero
        planned_budget = zero
        actual_budget = zero

        latest = {}
        for e in executors:
            key = (e.tenant_id, e.task_id, e.user_id, e.role_in_task)
            if key not in latest or (e.assigned_at, e.id) > (
                latest[key].assigned_at, latest[key].id
            ):
                latest[key] = e

        for e in executors:
            rate = Decimal(e.hourly_rate or 0)
            key = (e.tenant_id, e.task_id, e.user_id, e.role_in_task)
            planned = (e.planned or zero) if latest[key] is e else zero
            hours = e.hours if e.hours is not None else zero

            planned_hours += planned
            actual_hours += hours
            planned_budget += planned * rate
            actual_budget += hours * rate

        return planned_hours, actual_hours, planned_budget, actual_budget

    async def get_executor_totals_by_task_ids(
        self, task_ids: list[int], tenant_id: int
    ) -> dict[int, dict[str, Decimal]]:
        """Агрегаты по исполнителям на задачу, одним запросом.

        Возвращает:
          {task_id: {
              "executors_estimated_hours":  Decimal,
              "executors_actual_hours":     Decimal,
              "executors_estimated_budget": Decimal,
              "executors_actual_budget":    Decimal,
          }}

        Снятые и неактивные исполнители сохраняют вклад в план и факт.
        Задачи без исполнителей в результат не попадают.
        """
        if not task_ids:
            return {}

        zero = literal(Decimal(0), Numeric(12, 2))

        newer = aliased(Executor)
        has_newer = exists(select(newer.id).where(
            newer.tenant_id == Executor.tenant_id,
            newer.task_id == Executor.task_id,
            newer.user_id == Executor.user_id,
            newer.role_in_task == Executor.role_in_task,
            or_(
                newer.assigned_at > Executor.assigned_at,
                and_(newer.assigned_at == Executor.assigned_at, newer.id > Executor.id),
            ),
        ))
        planned = case((has_newer, zero), else_=func.coalesce(Executor.planned, zero))
        planned_amount = planned * func.coalesce(
            cast(Executor.hourly_rate, Numeric(12, 2)), zero
        )
        actual_amount = func.coalesce(Executor.hours, zero) * func.coalesce(
            cast(Executor.hourly_rate, Numeric(12, 2)), zero
        )
        overtime_uplifts = (
            select(
                WorkOvertime.assignment_id,
                func.sum(
                    WorkOvertime.overtime_cost
                    - WorkOvertime.overtime_hours
                    * func.coalesce(Executor.hourly_rate, 0)
                ).label("amount"),
            )
            .join(Executor, Executor.id == WorkOvertime.assignment_id)
            .where(
                WorkOvertime.tenant_id == tenant_id,
                WorkOvertime.task_id.in_(task_ids),
                WorkOvertime.is_actual.is_(True),
            )
            .group_by(WorkOvertime.assignment_id)
            .subquery()
        )
        actual_amount += func.coalesce(overtime_uplifts.c.amount, zero)

        stmt = (
            select(
                Executor.task_id,
                func.coalesce(func.sum(planned), zero).label(
                    "estimated_hours"
                ),
                func.coalesce(func.sum(Executor.hours), zero).label("actual_hours"),
                func.coalesce(func.sum(planned_amount), zero).label("estimated_budget"),
                func.coalesce(func.sum(actual_amount), zero).label("actual_budget"),
            )
            .outerjoin(
                overtime_uplifts,
                overtime_uplifts.c.assignment_id == Executor.id,
            )
            .where(
                Executor.task_id.in_(task_ids),
                Executor.tenant_id == tenant_id,
            )
            .group_by(Executor.task_id)
        )
        rows = (await self.db_session.execute(stmt)).all()

        return {
            task_id: {
                "executors_estimated_hours": est_h,
                "executors_actual_hours": act_h,
                "executors_estimated_budget": est_b,
                "executors_actual_budget": act_b,
            }
            for task_id, est_h, act_h, est_b, act_b in rows
        }

    # ---------- read ----------

    async def list_tasks(
        self,
        user: User,
        filters: TaskFilters,
        user_ids: list[int] | None = None,
    ) -> list[Task]:
        tenant_id = user.tenant_id
        stmt = select(Task).where(task_scope(user))
        stmt = self._apply_filters(stmt, filters, user_ids)
        stmt = self._apply_sort_and_pagination(stmt, filters).options(
            selectinload(Task.tags),
            selectinload(Task.executors).selectinload(Executor.user),
            with_loader_criteria(
                Executor,
                and_(
                    Executor.tenant_id == tenant_id,
                    Executor.user.has(User.tenant_id == tenant_id),
                ),
                loader_only=True,
            ),
            with_loader_criteria(GithubLabel, GithubLabel.tenant_id == tenant_id),
        )
        result = await self.db_session.execute(stmt)
        return list(result.scalars().unique().all())

    async def count(
        self,
        user: User,
        filters: TaskFilters,
        user_ids: list[int] | None = None,
    ) -> int:
        stmt = select(func.count(Task.id)).select_from(Task).where(task_scope(user))
        stmt = self._apply_filters(stmt, filters, user_ids)
        return (await self.db_session.execute(stmt)).scalar_one()

    async def get_filter_assignees(self, user: User) -> list[User]:
        assignment = (
            select(Executor.id)
            .join(Task, Task.id == Executor.task_id)
            .where(
                Executor.user_id == User.id,
                task_scope(user),
                Executor.tenant_id == user.tenant_id,
                Executor.removed.is_(False),
                Executor.is_active.is_(True),
            )
            .correlate(User)
        )
        stmt = (
            select(User)
            .where(User.tenant_id == user.tenant_id, assignment.exists())
            .order_by(User.name)
        )
        return list(await self.db_session.scalars(stmt))

    async def get_filter_tags(self, user: User) -> list[GithubLabel]:
        stmt = select(GithubLabel).where(GithubLabel.tenant_id == user.tenant_id)
        if user.role != TenantRole.OWNER:
            stmt = stmt.where(GithubLabel.tasks.any(task_scope(user)))
        return list(await self.db_session.scalars(stmt))

    async def get_by_id(
        self, task_id: int, user: User, *, for_update: bool = False
    ) -> Task | None:
        stmt = (
            select(Task)
            .where(Task.id == task_id, task_scope(user))
            .options(
                selectinload(Task.tags),
                selectinload(Task.executors).selectinload(Executor.user),
                with_loader_criteria(
                    Executor,
                    and_(
                        Executor.tenant_id == user.tenant_id,
                        Executor.user.has(User.tenant_id == user.tenant_id),
                    ),
                    loader_only=True,
                ),
                with_loader_criteria(
                    GithubLabel, GithubLabel.tenant_id == user.tenant_id
                ),
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none()


def get_task_repository(db_session: DbSessionDeps) -> TaskRepository:
    return TaskRepository(db_session)


TaskRepoDeps = Annotated[TaskRepository, Depends(get_task_repository)]
