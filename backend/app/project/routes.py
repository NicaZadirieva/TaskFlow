from typing import Literal

from fastapi import APIRouter
from fastapi.responses import Response

from app.overtime.schema import ProjectOvertimeRule
from app.project.schema import (
    CreateProjectRequest,
    CreateProjectResponse,
    ProjectClientsRequest,
    ProjectExecutorIn,
    ProjectExecutorOut,
    ProjectOut,
    ProjectQualificationSettings,
    ProjectRateIn,
    ProjectRateOut,
    UpdateProjectBudgetRequest,
)
from app.project.service import ProjectServiceDeps
from app.task.access import ActiveUserDeps

router = APIRouter(prefix="/v1/project", tags=["Projects"])


@router.get("/{project_id}/assignment-history/export", response_class=Response)
async def export_assignment_history(
    project_id: int,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
    format: Literal["csv", "excel"] = "csv",
):
    """Download the full accessible assignment history of one project."""
    content = await service.export_assignment_history(user, project_id, format)
    extension = "csv" if format == "csv" else "xlsx"
    media_type = (
        "text/csv"
        if format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="project_{project_id}_assignments.{extension}"'
        },
    )


@router.get("/{project_id}/qualification-settings")
async def get_project_qualification_settings(
    project_id: int, service: ProjectServiceDeps, user: ActiveUserDeps
) -> ProjectQualificationSettings:
    """Read the project-wide assignment qualification settings."""
    return await service.get_qualification_settings(user, project_id)


@router.put("/{project_id}/qualification-settings", status_code=204)
async def save_project_qualification_settings(
    project_id: int,
    dto: ProjectQualificationSettings,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
) -> None:
    """Replace the project-wide assignment qualification settings."""
    await service.save_qualification_settings(user, project_id, dto)


@router.get("/{project_id}/overtime-rule", response_model=ProjectOvertimeRule | None)
async def get_project_overtime_rule(
    project_id: int, service: ProjectServiceDeps, user: ActiveUserDeps
) -> ProjectOvertimeRule | None:
    """Read the project overtime coefficient rule; None means specialist tariffs apply."""
    return await service.get_overtime_rule(user, project_id)


@router.put("/{project_id}/overtime-rule", status_code=204)
async def save_project_overtime_rule(
    project_id: int,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
    dto: ProjectOvertimeRule | None = None,
) -> None:
    """Replace or clear the project overtime coefficient rule as OWNER."""
    await service.save_overtime_rule(user, project_id, dto)


@router.get("/{project_id}/rates", response_model=list[ProjectRateOut])
async def get_project_rates(
    project_id: int, service: ProjectServiceDeps, user: ActiveUserDeps
):
    return await service.get_project_rates(user, project_id)


@router.get("/{project_id}/executors", response_model=list[ProjectExecutorOut])
async def get_project_executors(
    project_id: int, service: ProjectServiceDeps, user: ActiveUserDeps
):
    return await service.get_project_executors(user, project_id)


@router.post("/{project_id}/executors", status_code=204)
async def add_project_executor(
    project_id: int,
    dto: ProjectExecutorIn,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
):
    await service.add_project_executor(user, project_id, dto.user_id)


@router.delete("/{project_id}/executors/{user_id}", status_code=204)
async def remove_project_executor(
    project_id: int,
    user_id: int,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
):
    await service.remove_project_executor(user, project_id, user_id)


@router.put("/{project_id}/rates", status_code=204)
async def replace_project_rates(
    project_id: int,
    rates: list[ProjectRateIn],
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
):
    await service.replace_project_rates(user, project_id, rates)


@router.post("/create", response_model=CreateProjectResponse, status_code=201)
async def create_project(
    dto: CreateProjectRequest, service: ProjectServiceDeps, user: ActiveUserDeps
) -> CreateProjectResponse:
    project = await service.create_project(user, dto)
    return CreateProjectResponse(id=project.id)


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    service: ProjectServiceDeps, user: ActiveUserDeps
) -> list[ProjectOut]:
    return await service.list_accessible_projects(user)


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: int, service: ProjectServiceDeps, user: ActiveUserDeps
) -> ProjectOut:
    return await service.get_accessible_project(user, project_id)


@router.patch("/{project_id}/budget", status_code=204)
async def update_project_budget(
    project_id: int,
    dto: UpdateProjectBudgetRequest,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
) -> None:
    await service.update_project_budget(user, project_id, dto)


@router.put("/{project_id}/clients", status_code=204)
async def replace_project_clients(
    project_id: int,
    dto: ProjectClientsRequest,
    service: ProjectServiceDeps,
    user: ActiveUserDeps,
) -> None:
    """Replace client memberships for an owned project in the current tenant."""
    await service.replace_project_clients(user, project_id, dto)
