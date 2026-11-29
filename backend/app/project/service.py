from decimal import Decimal
from typing import Annotated

from fastapi import Depends, HTTPException

from app.project.models import Project
from app.project.repository import ProjectRepositoryDeps
from app.project.schema import (
    CreateProjectRequest,
    ProjectOut,
    ProjectQualificationSettings,
    ProjectTaskOut,
    UpdateProjectBudgetRequest,
)
from app.task.access import require_assignees_in_tenant
from app.task.models import Status
from app.task.repository import TaskRepoDeps
from app.user.models import TenantRole, User


class ProjectService:
    def __init__(
        self, repository: ProjectRepositoryDeps, task_repository: TaskRepoDeps
    ):
        self.repository = repository
        self.task_repository = task_repository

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

    async def get_project_rates(self, user: User, project_id: int):
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        if not await self.repository.list_accessible_projects(user, project_id):
            raise HTTPException(404, "Project not found")
        return await self.repository.list_project_rates(project_id)

    async def replace_project_rates(self, user: User, project_id: int, rates):
        existing = await self.get_project_rates(user, project_id)
        keys = {(rate.user_id, rate.role) for rate in rates}
        if len(keys) != len(rates):
            raise HTTPException(422, "Duplicate user and role")
        await require_assignees_in_tenant(
            self.repository.db_session, {rate.user_id for rate in rates}, user.tenant_id
        )
        previous = {(rate.user_id, rate.role): rate.hourly_rate for rate in existing}
        updated = {(rate.user_id, rate.role): rate.hourly_rate for rate in rates}
        removed_user_ids = {rate.user_id for rate in existing} - {
            rate.user_id for rate in rates
        }
        if removed_user_ids:
            started_assignee_ids = await self.repository.get_started_task_assignee_ids(
                project_id, user.tenant_id
            )
            if removed_user_ids & started_assignee_ids:
                raise HTTPException(
                    409,
                    "Нельзя удалить исполнителя из проекта: у него есть задачи "
                    "в статусе IN_PROGRESS или DONE",
                )
        changed_keys = {
            (user_id, role)
            for user_id, role in previous.keys() | updated.keys()
            if previous.get((user_id, role)) != updated.get((user_id, role))
        }
        locked_user_ids = await self.repository.get_rate_locked_user_ids(
            project_id, user.tenant_id
        )
        if {user_id for user_id, _ in changed_keys} & locked_user_ids:
            raise HTTPException(
                409, "Cannot change rates for active assignees in a started project"
            )
        await self.repository.replace_project_rates(
            project_id, rates, user.tenant_id, changed_keys
        )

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
        return await self.repository.save_project(
            Project(
                tenant_id=user.tenant_id,
                name=dto.name,
                description=dto.description,
                budget_hours=dto.budget_hours,
                budget=dto.budget,
                deadline=dto.deadline,
                client_id=dto.client_id,
            )
        )

    async def update_project_budget(
        self, user: User, project_id: int, dto: UpdateProjectBudgetRequest
    ) -> None:
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        projects = await self.repository.list_accessible_projects(user, project_id)
        if not projects:
            raise HTTPException(404, "Project not found")
        project = projects[0]
        project.budget = dto.budget
        project.budget_hours = dto.budget_hours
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
        for project in projects:
            project_tasks = [task for task in tasks if task.project_id == project.id]
            done = sum(task.status == Status.DONE for task in project_tasks)
            result.append(
                ProjectOut(
                    id=project.id,
                    name=project.name,
                    budget_hours=project.budget_hours,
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
                        ProjectTaskOut(id=t.id, title=t.title, status=t.status)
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
    repository: ProjectRepositoryDeps, task_repository: TaskRepoDeps
) -> ProjectService:
    return ProjectService(repository, task_repository)


ProjectServiceDeps = Annotated[ProjectService, Depends(get_project_service)]
