from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, NoReturn
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException
from sqlalchemy import and_, exists, func, or_, select, update
from sqlalchemy.orm import aliased, selectinload, with_loader_criteria
from sqlalchemy.orm.exc import StaleDataError

from app.executor.models import Executor
from app.executor.schema import AddHoursToExecutorRequest, TaskActivityKind
from app.github_label.models import GithubLabel
from app.notification.models import Notification
from app.overtime.models import TimeEntry, WorkHours, WorkOvertime
from app.overtime.schema import ProjectOvertimeRule, WorkSchedule
from app.overtime.service import apply_project_overtime_rule, mark_overtime_estimates
from app.project.models import Project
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
        """Lock a tenant task to serialize assignment changes against it."""
        stmt = (
            select(Task)
            .where(Task.id == task_id, Task.tenant_id == tenant_id)
            .with_for_update()
        )
        return await self.db_session.scalar(stmt)

    async def save(self, assigned: Executor) -> Executor:
        """Commit the assignment and staged audit events as one versioned transaction."""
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
                # The assignment tenant alone is insufficient if its user link is inconsistent.
                Executor.user.has(User.tenant_id == tenant_id),
            )
            .values(
                hours=func.coalesce(Executor.hours, 0) + hours,
                version=Executor.version + 1,
            )
            .returning(Executor)
            # Refresh the returned ORM entity without a second synchronization pass for this bulk update.
            .execution_options(populate_existing=True, synchronize_session=False)
        )
        result = await self.db_session.execute(stmt)
        assigned = await self._require_active_assignment(result.scalar_one_or_none())
        if actor_id is not None:
            await self._record_hours_activity(tenant_id, dto, hours, actor_id, assigned)
        if dto.comment is not None and dto.comment.strip():
            self._record_hours_comment(
                dto.task_id, dto.comment.strip(), tenant_id, actor_id
            )
        if dto.local_started_at is not None and actor_id is not None:
            await self._mark_dated_overtime(tenant_id, dto.user_id, actor_id)
        await self.db_session.commit()
        await self.db_session.refresh(assigned)
        return assigned

    async def correct_time_entry(
        self,
        activity_id: int,
        user_id: int,
        local_started_at: datetime,
        hours: Decimal,
        schedule: dict,
        assignment: Executor,
        actor_id: int,
    ) -> None:
        """Update the normalized interval paired with a dated hours activity."""
        from zoneinfo import ZoneInfo

        from sqlalchemy.dialects.postgresql import Range

        entry = await self.db_session.scalar(
            select(TimeEntry).where(TimeEntry.task_activity_id == activity_id)
        )
        if entry is None:
            raise HTTPException(409, "Normalized time entry is missing")
        timezone = schedule.get("timezone")
        if not timezone:
            raise HTTPException(409, "Update the work schedule with an IANA timezone")
        started_at = local_started_at.replace(tzinfo=ZoneInfo(timezone))
        round_trip = started_at.astimezone(UTC).astimezone(ZoneInfo(timezone))
        if round_trip.replace(tzinfo=None) != local_started_at:
            raise HTTPException(422, "Local time does not exist in this timezone")
        ended_at = started_at + timedelta(hours=float(hours))
        overlap = await self.db_session.scalar(
            select(TimeEntry.id).where(
                TimeEntry.user_id == user_id,
                TimeEntry.id != entry.id,
                TimeEntry.started_at < ended_at,
                TimeEntry.ended_at > started_at,
            ).limit(1)
        )
        if overlap is not None:
            raise HTTPException(409, "Time entry overlaps existing work")
        entry.started_at = started_at
        entry.ended_at = ended_at
        entry.duration_hours = hours
        entry.work_period = (
            Range(started_at, ended_at, bounds="[)")
            if self.db_session.bind.dialect.name == "postgresql"
            else f"[{started_at.isoformat()},{ended_at.isoformat()})"
        )
        entry.created_by = actor_id

    async def _require_active_assignment(self, assigned: Executor | None) -> Executor:
        if assigned is None:
            await self._rollback_missing_assignment()
        return assigned

    async def _rollback_missing_assignment(self) -> NoReturn:
        await self.db_session.rollback()
        raise HTTPException(404, "Active assignment not found")

    async def _record_hours_activity(
        self,
        tenant_id: int,
        dto: AddHoursToExecutorRequest,
        hours: Decimal,
        actor_id: int,
        assigned: Executor,
    ) -> None:
        local_details = {}
        started_at = None
        ended_at = None
        period = None
        if dto.local_started_at is not None:
            local_details = await self._dated_work_details(tenant_id, dto, assigned)
            started_at = local_details.pop("_started_at")
            ended_at = started_at + timedelta(hours=float(hours))
            overlap = await self.db_session.scalar(
                select(TimeEntry.id).where(
                    TimeEntry.user_id == dto.user_id,
                    TimeEntry.started_at < ended_at,
                    TimeEntry.ended_at > started_at,
                ).limit(1)
            )
            if overlap is not None:
                raise HTTPException(409, "Time entry overlaps existing work")
            local_details["local_started_at"] = dto.local_started_at.isoformat()
        activity = TaskActivity(
                task_id=dto.task_id,
                tenant_id=tenant_id,
                actor_id=actor_id,
                kind=TaskActivityKind.HOURS_ADDED.value,
                details={
                    "assignment_id": assigned.id,
                    "user_id": dto.user_id,
                    "hours": str(hours),
                    "edit_allowed": False,
                    **local_details,
                },
            )
        self.db_session.add(activity)
        if started_at is not None and ended_at is not None:
            await self.db_session.flush()
            from sqlalchemy.dialects.postgresql import Range

            period = (
                Range(started_at, ended_at, bounds="[)")
                if self.db_session.bind.dialect.name == "postgresql"
                else f"[{started_at.isoformat()},{ended_at.isoformat()})"
            )
            self.db_session.add(
                TimeEntry(
                    assignment_id=assigned.id,
                    work_hours_id=local_details["work_hours_id"],
                    user_id=dto.user_id,
                    task_id=dto.task_id,
                    project_id=local_details.get("project_id"),
                    tenant_id=tenant_id,
                    started_at=started_at,
                    ended_at=ended_at,
                    duration_hours=hours,
                    work_period=period,
                    created_by=actor_id,
                    task_activity_id=activity.id,
                )
            )

    async def _dated_work_details(
        self, tenant_id: int, dto: AddHoursToExecutorRequest, assigned: Executor
    ) -> dict:
        local_started_at = dto.local_started_at
        if local_started_at is None:
            return {}
        specialist = await self.db_session.scalar(
            select(User).where(User.id == dto.user_id, User.tenant_id == tenant_id)
        )
        if specialist is None:
            raise HTTPException(404, "Assignee not found")
        task = await self.db_session.scalar(
            select(Task).where(Task.id == dto.task_id, Task.tenant_id == tenant_id)
        )
        schedule_row = None
        if task is not None and task.project_id is not None:
            schedule_row = await self.db_session.scalar(
                select(WorkHours).where(
                    WorkHours.user_id == dto.user_id,
                    WorkHours.project_id == task.project_id,
                    WorkHours.is_current.is_(True),
                )
            )
        if schedule_row is None:
            schedule_row = await self.db_session.scalar(
                select(WorkHours).where(
                    WorkHours.user_id == dto.user_id,
                    WorkHours.project_id.is_(None),
                    WorkHours.is_current.is_(True),
                )
            )
        if schedule_row is None:
            raise HTTPException(409, "A timezone-aware work schedule is required")
        schedule = WorkSchedule(
            strategy=schedule_row.work_strategy_type,
            start=schedule_row.work_interval_start or WorkSchedule().start,
            end=schedule_row.work_interval_end or WorkSchedule().end,
            daily_hours=schedule_row.work_daily_norm or WorkSchedule().daily_hours,
            timezone=schedule_row.timezone,
        )
        if schedule.timezone is None:
            raise HTTPException(409, "Update the work schedule with an IANA timezone")
        local_started_at = dto.local_started_at
        local_aware = local_started_at.replace(tzinfo=ZoneInfo(schedule.timezone))
        round_trip = local_aware.astimezone(UTC).astimezone(ZoneInfo(schedule.timezone))
        if round_trip.replace(tzinfo=None) != local_started_at:
            raise HTTPException(422, "Local time does not exist in this timezone")
        return {
            "local_started_at": local_started_at.isoformat(),
            "work_schedule": schedule.model_dump(mode="json"),
            "hourly_rate": assigned.hourly_rate,
            "work_hours_id": schedule_row.id,
            "project_id": task.project_id if task is not None else None,
            "_started_at": local_aware,
        }

    def _record_hours_comment(
        self,
        task_id: int,
        comment: str,
        tenant_id: int,
        actor_id: int | None,
    ) -> None:
        self.db_session.add(
            TaskActivity(
                task_id=task_id,
                tenant_id=tenant_id,
                actor_id=actor_id,
                kind="comment",
                details={"text": comment},
            )
        )

    async def _mark_dated_overtime(
        self, tenant_id: int, user_id: int, actor_id: int
    ) -> None:
        await self.db_session.flush()
        await mark_overtime_estimates(self, user_id, tenant_id, actor_id)

    async def get_work_entries(self, tenant_id: int, user_id: int) -> list[dict]:
        """Load normalized tenant-scoped time entries in their schedule timezone."""
        from zoneinfo import ZoneInfo

        rows = await self.db_session.execute(
            select(TimeEntry, WorkHours, Executor, Project)
            .join(WorkHours, WorkHours.id == TimeEntry.work_hours_id)
            .join(Executor, Executor.id == TimeEntry.assignment_id)
            .outerjoin(Project, Project.id == TimeEntry.project_id)
            .where(TimeEntry.tenant_id == tenant_id, TimeEntry.user_id == user_id)
        )
        entries = []
        for entry, schedule, assignment, project in rows:
            if schedule.timezone is None:
                continue
            started_at = entry.started_at
            if started_at.tzinfo is None:
                started_at = started_at.replace(tzinfo=UTC)
            local_start = started_at.astimezone(ZoneInfo(schedule.timezone))
            project_rule = (
                ProjectOvertimeRule.from_settings(project.overtime_rule_settings)
                if project is not None
                else None
            )
            entries.append(
                apply_project_overtime_rule(
                    {
                        "id": entry.task_activity_id,
                        "assignment_id": entry.assignment_id,
                        "user_id": entry.user_id,
                        "task_id": entry.task_id,
                        "project_id": entry.project_id,
                        "tenant_id": entry.tenant_id,
                        "work_hours_id": entry.work_hours_id,
                        "hours": str(entry.duration_hours),
                        "local_started_at": local_start.replace(tzinfo=None).isoformat(),
                        "hourly_rate": assignment.hourly_rate,
                        "work_schedule": {
                            "strategy": schedule.work_strategy_type,
                            "start": (schedule.work_interval_start or WorkSchedule().start).isoformat(),
                            "end": (schedule.work_interval_end or WorkSchedule().end).isoformat(),
                            "daily_hours": str(schedule.work_daily_norm or WorkSchedule().daily_hours),
                            "timezone": schedule.timezone,
                        },
                    },
                    project_rule,
                )
            )
        return entries

    async def replace_work_overtimes(
        self, tenant_id: int, user_id: int, rows: list[dict]
    ) -> None:
        """Upsert daily overtime and keep linked owner notifications durable."""
        existing_rows = list(
            await self.db_session.scalars(
                select(WorkOvertime).where(
                    WorkOvertime.tenant_id == tenant_id,
                    WorkOvertime.user_id == user_id,
                )
            )
        )
        existing_by_key = {
            (row.assignment_id, row.work_date): row for row in existing_rows
        }
        incoming_by_key = {
            (row["assignment_id"], row["work_date"]): row for row in rows
        }
        owner_id = await self.db_session.scalar(
            select(User.id)
            .where(
                User.tenant_id == tenant_id,
                User.role == TenantRole.OWNER,
                User.is_active.is_(True),
            )
            .order_by(User.id)
            .limit(1)
        )
        now = datetime.now(UTC)
        for key, current in existing_by_key.items():
            if key in incoming_by_key:
                continue
            current.is_actual = False
            notification = await self.db_session.get(
                Notification, current.notification_id
            ) if current.notification_id is not None else None
            if notification is not None and notification.status == "open":
                notification.status = "resolved"
                notification.resolved_at = now
        for values in rows:
            key = (values["assignment_id"], values["work_date"])
            current = existing_by_key.get(key)
            if current is None:
                current = WorkOvertime(**values)
                self.db_session.add(current)
                await self.db_session.flush()
            else:
                for field, value in values.items():
                    setattr(current, field, value)
            current.is_actual = True
            notification = await self.db_session.get(
                Notification, current.notification_id
            ) if current.notification_id is not None else None
            if current.overtime_hours <= 0:
                if notification is not None and notification.status == "open":
                    notification.status = "resolved"
                    notification.resolved_at = now
                continue
            if notification is None and owner_id is not None:
                notification = Notification(
                    tenant_id=tenant_id,
                    owner_id=owner_id,
                    project_id=current.project_id,
                    notification_type="work_overtime",
                    title="Зафиксирована переработка по проекту",
                )
                self.db_session.add(notification)
                await self.db_session.flush()
                current.notification_id = notification.id
            if notification is not None:
                if notification.status != "open":
                    notification.status = "open"
                    notification.view_at = None
                    notification.resolved_at = None
                notification.payload = {
                    "work_date": current.work_date.isoformat(),
                    "hours": str(current.overtime_hours),
                    "cost": str(current.overtime_cost),
                    "task_ids": [current.task_id],
                }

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
                TaskActivity.kind == TaskActivityKind.ESTIMATION_FAILED.value,
                TaskActivity.details["source"].as_string() == "overtime",
            )
            .limit(1)
        )
        if not task.estimation_failed:
            self._mark_task_estimation_failed(task)
        if existing is None:
            self._record_overtime_estimation(task_id, tenant_id, actor_id, user_id, hours)

    @staticmethod
    def _mark_task_estimation_failed(task: Task) -> None:
        task.estimation_failed = True
        task.version += 1
        task.updated_at = datetime.now(UTC)

    def _record_overtime_estimation(
        self,
        task_id: int,
        tenant_id: int,
        actor_id: int,
        user_id: int,
        hours: Decimal,
    ) -> None:
        self.db_session.add(
            TaskActivity(
                task_id=task_id,
                tenant_id=tenant_id,
                actor_id=actor_id,
                kind=TaskActivityKind.ESTIMATION_FAILED.value,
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
            # Lock the event so concurrent corrections cannot both consume approval.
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
        active_only: bool = False,
    ) -> Executor | None:
        stmt = (
            select(Executor)
            # Enforce tenant scope through both sides of the assignment relation.
            .join(Executor.user)
            .where(
                Executor.task_id == task_id,
                Executor.user_id == user_id,
                Executor.tenant_id == tenant_id,
                User.tenant_id == tenant_id,
            )
            .options(selectinload(Executor.task))
        )
        if assignment_id is not None:
            stmt = stmt.where(Executor.id == assignment_id)
        if role_in_task is not None:
            stmt = stmt.where(Executor.role_in_task == role_in_task)
        if active_only:
            stmt = stmt.where(Executor.removed.is_(False), Executor.is_active.is_(True))
        if for_update:
            # Lock the assignment row without locking its joined user row.
            stmt = stmt.with_for_update(of=Executor)
        result = await self.db_session.execute(stmt)
        return self._single_assignment_or_raise(list(result.scalars()))

    @staticmethod
    def _single_assignment_or_raise(assignments: list[Executor]) -> Executor | None:
        if len(assignments) > 1:
            raise HTTPException(422, "Assignment ID is required for multiple roles")
        return assignments[0] if assignments else None

    @staticmethod
    def _active_assignments(stmt):
        return stmt.where(Executor.removed.is_(False), Executor.is_active.is_(True))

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
        newer = aliased(Executor)
        stmt = select(func.sum(Executor.planned)).where(
            Executor.task_id == task_id,
            Executor.tenant_id == tenant_id,
            ~exists(select(newer.id).where(
                newer.tenant_id == Executor.tenant_id,
                newer.task_id == Executor.task_id,
                newer.user_id == Executor.user_id,
                newer.role_in_task == Executor.role_in_task,
                or_(
                    newer.assigned_at > Executor.assigned_at,
                    and_(newer.assigned_at == Executor.assigned_at, newer.id > Executor.id),
                ),
            )),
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
            stmt = self._active_assignments(stmt)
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
                # Keep nested task labels within the same tenant as their assignments.
                with_loader_criteria(
                    GithubLabel, GithubLabel.tenant_id == user.tenant_id
                ),
            )
            .order_by(Executor.task_id, Executor.id)
        )
        if only_active:
            stmt = self._active_assignments(stmt)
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
