import csv
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import delete, select

from app.executor.repository import QualificationRepoDeps
from app.notification.repository import sync_budget_overrun_notification
from app.overtime.schema import ProjectOvertimeRule
from app.overtime.service import calculate_daily_overtime
from app.project.models import Project, ProjectClient, ProjectRate
from app.project.repository import ProjectRepositoryDeps
from app.project.schema import (
    CreateProjectRequest,
    ProjectClientOut,
    ProjectClientsRequest,
    ProjectExecutorOut,
    ProjectOut,
    ProjectQualificationSettings,
    ProjectTaskOut,
    UpdateProjectBudgetRequest,
)
from app.task.access import require_assignees_in_tenant, require_qualified_roles
from app.task.models import Status
from app.task.repository import TaskRepoDeps
from app.user.models import TenantRole, User


def _assignment_history_date(created_at: datetime, format: str) -> str:
    """Keep spreadsheet timestamps as Moscow wall time while CSV uses ISO format."""
    from app.task.service import _export_due_date

    if format != "excel":
        return _export_due_date(created_at, format)
    timestamp = created_at
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    local = timestamp.astimezone(timezone(timedelta(hours=3))).replace(tzinfo=UTC)
    return str(
        (local - datetime(1899, 12, 30, tzinfo=UTC)).total_seconds() / 86400
    )


def _assignment_history_row(
    event, title: str, name: str | None, actor: str, format: str
) -> list[str]:
    labels = {
        "assigned": "Назначение",
        "reassigned": "Переназначение",
        "removed": "Удаление",
    }
    details = event.details
    return [
        str(event.task_id),
        title,
        str(details.get("user_id", "")),
        name or details.get("name", ""),
        details.get("role", ""),
        labels[event.kind],
        _assignment_history_date(event.created_at, format),
        actor,
        details.get("reason") or "" if event.kind == "removed" else "",
        details.get("reason") or "" if event.kind == "reassigned" else "",
    ]


def _assignment_history_csv(rows: list[list[str]]) -> bytes:
    from app.task.service import _csv_text

    output = StringIO(newline="")
    csv.writer(output, delimiter=";").writerows(
        [[_csv_text(cell) for cell in row] for row in rows]
    )
    return output.getvalue().encode("utf-8-sig")


class ProjectService:
    async def export_assignment_history(
        self, user: User, project_id: int, format: str
    ) -> bytes:
        """Export accessible project assignment events; raise 404 for inaccessible projects."""
        from app.task.service import _xlsx_workbook

        project = await self.get_accessible_project(user, project_id)
        events = await self.task_repository.project_assignment_history(user, project_id)
        rows = [
            [
                "ID задачи",
                "Задача",
                "ID исполнителя",
                "Исполнитель",
                "Роль",
                "Событие",
                "Дата",
                "Кто изменил",
                "Причина удаления",
                "Причина переназначения",
            ]
        ]
        for event, title, name, actor in events:
            rows.append(
                _assignment_history_row(event, title, name, actor, format)
            )
        if format == "csv":
            return _assignment_history_csv(rows)
        return _xlsx_workbook(
            rows,
            [
                ["Фильтр", "Значение"],
                ["Проект", project.name],
                ["ID проекта", str(project_id)],
            ],
            date_column=6,
        )

    def __init__(
        self,
        repository: ProjectRepositoryDeps,
        task_repository: TaskRepoDeps,
        qualification_repo: QualificationRepoDeps,
    ):
        self.repository = repository
        self.task_repository = task_repository
        self.qualification_repo = qualification_repo

    async def _get_owned_project(self, user: User, project_id: int) -> Project:
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        projects = await self.repository.list_accessible_projects(user, project_id)
        if not projects:
            raise HTTPException(404, "Project not found")
        return projects[0]

    async def get_qualification_settings(
        self, user: User, project_id: int
    ) -> ProjectQualificationSettings:
        """Return saved settings or standard mode for an accessible project."""
        project = await self._get_owned_project(user, project_id)
        return ProjectQualificationSettings.model_validate(
            project.qualification_settings or {}
        )

    async def save_qualification_settings(
        self, user: User, project_id: int, settings: ProjectQualificationSettings
    ) -> None:
        """Replace the settings for a project owned by the caller's tenant."""
        project = await self._get_owned_project(user, project_id)
        project.qualification_settings = settings.model_dump(mode="json")
        await self.repository.save_project(project)

    async def get_overtime_rule(
        self, user: User, project_id: int
    ) -> ProjectOvertimeRule | None:
        """Return saved specialist coefficient rules or None when none are set."""
        project = await self._get_owned_project(user, project_id)
        return ProjectOvertimeRule.from_settings(project.overtime_rule_settings)

    async def save_overtime_rule(
        self, user: User, project_id: int, rule: ProjectOvertimeRule | None
    ) -> None:
        """Save or clear specialist coefficient rules and refresh overtime cost."""
        project = await self._get_owned_project(user, project_id)
        await self._validate_overtime_specialists(user, rule)
        has_rules = rule is not None and bool(rule.specialists)
        project.overtime_rule_settings = (
            rule.model_dump(mode="json") if has_rules else None
        )
        await self.repository.save_project(project)
        await self._recalculate_project_overtimes(project_id, user.tenant_id)

    async def _validate_overtime_specialists(
        self, user: User, rule: ProjectOvertimeRule | None
    ) -> None:
        """Require every specialist override to target an active TEAM/OWNER user."""
        if rule is None:
            return
        requested = {entry.user_id for entry in rule.specialists}
        valid = await self.repository.get_active_specialist_ids(
            user.tenant_id, requested
        )
        if requested - valid:
            raise HTTPException(
                422,
                "Specialist must be an active TEAM or OWNER in the tenant",
            )

    async def _recalculate_project_overtimes(
        self, project_id: int, tenant_id: int
    ) -> None:
        """Refresh materialized daily overtime so totals use the new project rule."""
        from app.executor.repository import ExecutorRepository

        user_ids = await self.repository.list_project_entry_user_ids(
            project_id, tenant_id
        )
        executor_repo = ExecutorRepository(self.repository.db_session)
        for user_id in user_ids:
            entries = await executor_repo.get_work_entries(tenant_id, user_id)
            await executor_repo.replace_work_overtimes(
                tenant_id, user_id, calculate_daily_overtime(entries)
            )
        await self.repository.db_session.commit()

    async def get_project_rates(self, user: User, project_id: int):
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        if not await self.repository.list_accessible_projects(user, project_id):
            raise HTTPException(404, "Project not found")
        return await self.repository.list_project_rates(project_id)

    async def get_project_executors(
        self, user: User, project_id: int
    ) -> list[ProjectExecutorOut]:
        await self._get_owned_project(user, project_id)
        executors = await self.repository.list_project_executors(
            project_id, user.tenant_id
        )
        return [
            ProjectExecutorOut(
                id=executor.id,
                user_id=executor.user_id,
                user_name=executor.user.name,
            )
            for executor in executors
        ]

    async def add_project_executor(
        self, user: User, project_id: int, assignee_id: int
    ) -> None:
        await self._get_owned_project(user, project_id)
        assignee = await self.repository.db_session.scalar(
            select(User).where(
                User.id == assignee_id,
                User.tenant_id == user.tenant_id,
                User.is_active.is_(True),
                User.role.in_([TenantRole.OWNER, TenantRole.TEAM]),
            )
        )
        if assignee is None:
            raise HTTPException(404, "Assignee not found")
        existing = await self.repository.get_project_executor(
            user.tenant_id, project_id, assignee_id
        )
        if existing is not None:
            raise HTTPException(409, "User is already in this project")
        await self.repository.add_project_executor(
            project_id, assignee_id, user.tenant_id
        )

    async def remove_project_executor(
        self, user: User, project_id: int, assignee_id: int
    ) -> None:
        await self._get_owned_project(user, project_id)
        executor = await self.repository.get_project_executor(
            user.tenant_id, project_id, assignee_id
        )
        if executor is None:
            raise HTTPException(404, "Project executor not found")
        assigned_user_ids = await self.repository.get_project_assignee_ids_with_history(
            project_id, user.tenant_id
        )
        if assignee_id in assigned_user_ids:
            raise HTTPException(
                409, "Cannot remove a project executor with assignment history"
            )
        await self.repository.db_session.execute(
            delete(ProjectRate).where(
                ProjectRate.project_id == project_id,
                ProjectRate.user_id == assignee_id,
            )
        )
        await self.repository.delete_project_executor(executor)

    async def replace_project_rates(self, user: User, project_id: int, rates):
        existing = await self.get_project_rates(user, project_id)
        keys = {(rate.user_id, rate.role) for rate in rates}
        if len(keys) != len(rates):
            raise HTTPException(422, "Duplicate user and role")
        await require_assignees_in_tenant(
            self.repository.db_session,
            {rate.user_id for rate in rates},
            user.tenant_id,
        )
        assignments = [(rate.user_id, rate.role) for rate in rates]
        existing_pairs = [(rate.user_id, rate.role) for rate in existing]
        qualified = await self.qualification_repo.get_qualified_roles(
            user.tenant_id, {user_id for user_id, _ in assignments}
        )
        require_qualified_roles(
            assignments,
            qualified,
            existing_pairs,
        )
        previous = {(rate.user_id, rate.role): rate.hourly_rate for rate in existing}
        updated = {(rate.user_id, rate.role): rate.hourly_rate for rate in rates}
        removed_user_ids = {rate.user_id for rate in existing} - {
            rate.user_id for rate in rates
        }
        if removed_user_ids:
            assigned_user_ids = await self.repository.get_project_assignee_ids_with_history(
                project_id, user.tenant_id
            )
            if removed_user_ids & assigned_user_ids:
                raise HTTPException(
                    409,
                    "Cannot remove a project executor with assignment history",
                )
        changed_keys = {
            (user_id, role)
            for user_id, role in previous.keys() | updated.keys()
            if previous.get((user_id, role)) != updated.get((user_id, role))
        }
        locked_rate_keys = await self.repository.get_rate_locked_user_ids(
            project_id, user.tenant_id
        )
        if changed_keys & locked_rate_keys:
            raise HTTPException(
                409, "Cannot change rates with assignment history"
            )
        await self.repository.replace_project_rates(
            project_id, rates, user.tenant_id, changed_keys
        )

    async def _validate_clients(self, user: User, clients) -> None:
        for entry in clients:
            if not await self.repository.is_active_client_in_tenant(
                entry.user_id, user.tenant_id
            ):
                raise HTTPException(404, "Client not found")

    async def replace_project_clients(
        self, user: User, project_id: int, dto: ProjectClientsRequest
    ) -> None:
        """Replace clients for an owned project; reject clients outside the tenant."""
        project = await self._get_owned_project(user, project_id)
        await self._validate_clients(user, dto.clients)
        existing = {entry.user_id: entry for entry in project.clients}
        project.clients = [
            existing.get(entry.user_id)
            or ProjectClient(user_id=entry.user_id, importance=entry.importance)
            for entry in dto.clients
        ]
        for entry, values in zip(project.clients, dto.clients):
            for key, value in values.model_dump(exclude={"user_id"}).items():
                setattr(entry, key, value)
        project.client_id = None
        await self.repository.save_project(project)

    async def create_project(self, user: User, dto: CreateProjectRequest) -> Project:
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        if (
            dto.client_id is not None
            and not await self.repository.is_active_client_in_tenant(
                dto.client_id, user.tenant_id
            )
        ):
            raise HTTPException(404, "Client not found")
        await self._validate_clients(user, dto.clients)
        if dto.client_id is not None and dto.clients:
            raise HTTPException(422, "Use clients or client_id, not both")
        return await self.repository.save_project(
            Project(
                tenant_id=user.tenant_id,
                name=dto.name,
                description=dto.description,
                budget_hours=dto.budget_hours,
                budget=dto.budget,
                deadline=dto.deadline,
                client_id=dto.client_id,
                clients=[ProjectClient(**entry.model_dump()) for entry in dto.clients],
            )
        )

    async def update_project_budget(
        self, user: User, project_id: int, dto: UpdateProjectBudgetRequest
    ) -> None:
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        project = await self.repository.get_project_for_update(
            project_id, user.tenant_id
        )
        if project is None:
            raise HTTPException(404, "Project not found")
        project.budget = dto.budget
        project.budget_hours = dto.budget_hours
        await sync_budget_overrun_notification(
            self.repository.db_session, project.id, user.tenant_id
        )
        await self.repository.save_project(project)

    async def list_accessible_projects(
        self, user: User, project_id: int | None = None
    ) -> list[ProjectOut]:
        """Return visible projects and estimates from saved assignment rates.

        Only tasks allowed by the user's tenant and role contribute to totals.
        Historical assignments are retained; missing rates or hours contribute zero.
        """
        projects = await self.repository.list_accessible_projects(user, project_id)
        tasks = await self.repository.list_accessible_project_tasks(
            user, [project.id for project in projects]
        )
        result = []
        totals = await self.task_repository.get_executor_totals_by_task_ids(
            [task.id for task in tasks], user.tenant_id
        )
        gaps = await self.task_repository.get_missing_knowledge_counts(
            user, [task.id for task in tasks]
        )
        threshold = await self.task_repository.get_knowledge_risk_threshold(user)
        for project in projects:
            project_tasks = [task for task in tasks if task.project_id == project.id]
            done = sum(task.status == Status.DONE for task in project_tasks)
            result.append(
                ProjectOut(
                    id=project.id,
                    name=project.name,
                    clients=[
                        ProjectClientOut(
                            user_id=entry.user_id,
                            importance=entry.importance,
                            name=entry.user.name,
                            job_title=entry.job_title,
                            contact_topics=entry.contact_topics,
                            phone=entry.phone,
                            contact_time=entry.contact_time,
                        )
                        for entry in project.clients
                    ]
                    + (
                        [
                            ProjectClientOut(
                                user_id=project.client_id,
                                importance="primary",
                                name=project.legacy_client.name,
                            )
                        ]
                        if project.legacy_client is not None
                        and project.client_id
                        not in {entry.user_id for entry in project.clients}
                        else []
                    ),
                    budget_hours=project.budget_hours,
                    description=project.description,
                    budget=project.budget,
                    preliminary_estimate=sum(
                        (
                            totals.get(task.id, {}).get(
                                "executors_estimated_budget", Decimal(0)
                            )
                            for task in project_tasks
                        ),
                        Decimal(0),
                    ),
                    deadline=project.deadline,
                    tasks=[
                        ProjectTaskOut(
                            id=t.id,
                            preliminary_estimate=totals.get(t.id, {}).get(
                                "executors_estimated_budget", Decimal(0)
                            ),
                            title=t.title,
                            status=t.status,
                            missing_knowledge_count=gaps.get(t.id, 0),
                            knowledge_high_risk=gaps.get(t.id, 0) >= threshold,
                        )
                        for t in project_tasks
                    ],
                    progress=round(done * 100 / len(project_tasks))
                    if project_tasks
                    else 0,
                )
            )
        return result

    async def get_accessible_project(self, user: User, project_id: int) -> ProjectOut:
        projects = await self.list_accessible_projects(user, project_id)
        if not projects:
            raise HTTPException(404, "Project not found")
        return projects[0]


def get_project_service(
    repository: ProjectRepositoryDeps,
    task_repository: TaskRepoDeps,
    qualification_repo: QualificationRepoDeps,
) -> ProjectService:
    return ProjectService(repository, task_repository, qualification_repo)


ProjectServiceDeps = Annotated[ProjectService, Depends(get_project_service)]
