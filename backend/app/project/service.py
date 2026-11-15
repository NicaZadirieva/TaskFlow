from typing import Annotated

from fastapi import Depends, HTTPException

from app.project.models import Project
from app.project.repository import ProjectRepositoryDeps
from app.project.schema import (
    CreateProjectRequest,
    ProjectOut,
    ProjectTaskOut,
    UpdateProjectBudgetRequest,
)
from app.task.access import require_assignees_in_tenant
from app.task.models import Status
from app.user.models import TenantRole, User


class ProjectService:
    def __init__(self, repository: ProjectRepositoryDeps):
        self.repository = repository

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
        changed_user_ids = {
            user_id
            for user_id, role in previous.keys() | updated.keys()
            if previous.get((user_id, role)) != updated.get((user_id, role))
        }
        locked_user_ids = await self.repository.get_rate_locked_user_ids(
            project_id, user.tenant_id
        )
        if changed_user_ids & locked_user_ids:
            raise HTTPException(
                409, "Cannot change rates for active assignees in a started project"
            )
        await self.repository.replace_project_rates(project_id, rates)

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
        projects = await self.repository.list_accessible_projects(user, project_id)
        tasks = await self.repository.list_accessible_project_tasks(
            user, [project.id for project in projects]
        )
        result = []
        for project in projects:
            project_tasks = [task for task in tasks if task.project_id == project.id]
            done = sum(task.status == Status.DONE for task in project_tasks)
            result.append(
                ProjectOut(
                    id=project.id,
                    name=project.name,
                    budget_hours=project.budget_hours,
                    budget=project.budget,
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


def get_project_service(repository: ProjectRepositoryDeps) -> ProjectService:
    return ProjectService(repository)


ProjectServiceDeps = Annotated[ProjectService, Depends(get_project_service)]
