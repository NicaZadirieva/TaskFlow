from typing import Annotated, Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.github_label.schema import GithubLabelOut
from app.overtime.schema import ProjectOvertimeWarning
from app.shared.settings import Settings
from app.task.access import ActiveUserDeps, TaskAccessDeps
from app.task.schema import (
    CreateTaskRequest,
    CreateTaskResponse,
    CsvIntList,
    FitEstimateOptions,
    FitEstimateRequest,
    FitEstimateResponse,
    TaskActivityOut,
    TaskCommentRequest,
    TaskDeadlineWarning,
    TaskFiltersDeps,
    TaskOut,
    TasksOut,
    TaskStatisticsOut,
    UpdateTaskProjectRequest,
    UpdateTaskRequest,
    UpdateTaskStatusRequest,
    UserShortOut,
)
from app.task.service import TaskServiceDeps

router = APIRouter(prefix="/v1/task", tags=["Tasks"])
settings = Settings()  # type: ignore


@router.post("/{task_id}/images", status_code=201)
async def upload_task_image(
    task_id: int,
    user: ActiveUserDeps,
    access: TaskAccessDeps,
    service: TaskServiceDeps,
    image: UploadFile = File(...),
) -> dict[str, str]:
    """Upload an image to storage for an accessible task."""
    await access.require_task(task_id)
    return {"url": await service.upload_task_image(task_id, user, image)}


@router.get("/overtime-warnings", response_model=list[ProjectOvertimeWarning])
async def get_overtime_warnings(user: ActiveUserDeps, service: TaskServiceDeps):
    """Return project-level overtime totals above zero for internal users only."""
    return await service.get_overtime_warnings(user)


@router.get("/deadline-warnings", response_model=list[TaskDeadlineWarning])
async def get_deadline_warnings(user: ActiveUserDeps, service: TaskServiceDeps):
    """List accessible tasks with project deadline or remaining-effort conflicts."""
    return await service.get_deadline_warnings(user)


@router.get("/export", response_class=Response)
async def export_tasks(
    filters: TaskFiltersDeps,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
    format: Literal["csv", "excel"] = "csv",
    user_ids: Annotated[CsvIntList | None, Query(explode=False)] = None,
) -> Response:
    """Download the accessible filtered task page as CSV or an Excel workbook."""
    content = await service.export_tasks(user, filters, user_ids, format)
    extension = "csv" if format == "csv" else "xlsx"
    media_type = (
        "text/csv; charset=utf-8"
        if format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    return Response(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="tasks.{extension}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/fit-estimate/options", response_model=FitEstimateOptions)
async def get_fit_estimate_options(
    user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> FitEstimateOptions:
    """Expose preview capabilities to active owners; reject other roles with 403."""
    access.require_owner()
    return FitEstimateOptions(
        qualification_enabled=settings.FIT_ESTIMATE_QUALIFICATION_ENABLED
    )


@router.post(
    "/fit-estimate",
    response_model=FitEstimateResponse,
    response_model_exclude_none=True,
)
async def fit_task_estimate(
    dto: FitEstimateRequest,
    user: ActiveUserDeps,
    service: TaskServiceDeps,
    access: TaskAccessDeps,
) -> FitEstimateResponse:
    """Preview additional assignees without changing existing hours or assignments."""
    access.require_owner()
    return await service.fit_estimate(user, dto)


@router.get("/statistics", response_model=TaskStatisticsOut)
async def get_task_statistics(
    user: ActiveUserDeps,
    service: TaskServiceDeps,
    project_id: Annotated[int | None, Query(gt=0)] = None,
):
    """Return counts and totals for accessible tasks in the requested project."""
    return await service.get_statistics(user, project_id)


@router.put("/{task_id}")
async def update_task(
    task_id: int,
    dto: UpdateTaskRequest,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> dict[str, int]:
    access.require_owner()
    await access.require_task(task_id)
    version = await service.update_task(task_id, user, dto)
    return {"version": version}


@router.patch("/{task_id}/status")
async def update_task_status(
    task_id: int,
    dto: UpdateTaskStatusRequest,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
) -> dict[str, int]:
    """Change an accessible task's status for an owner or active assignee."""
    return {"version": await service.update_status(task_id, user, dto)}


@router.patch("/{task_id}/project", status_code=204)
async def update_task_project(
    task_id: int,
    dto: UpdateTaskProjectRequest,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> None:
    access.require_owner()
    await access.require_task(task_id)
    await service.update_project(task_id, user, dto.project_id)


@router.post(
    "/create",
    response_model=CreateTaskResponse,
    status_code=201,
    summary="Создать задачу",
)
async def create_task(
    dto: CreateTaskRequest,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> CreateTaskResponse:
    executors = dto.executors or []
    assignee_ids = {executor.user_id for executor in executors}
    await access.require_create(dto.project_id, assignee_ids)
    if len(
        {(executor.user_id, executor.role_in_task) for executor in executors}
    ) != len(executors):
        raise HTTPException(422, "Duplicate assignee")
    task = await service.create_task(
        tenant_id=user.tenant_id,
        user_id=user.id,
        dto=dto,
    )
    return CreateTaskResponse(id=task.id, tenant_id=task.tenant_id)


@router.get(
    "/my",
    response_model=TasksOut,
    summary="Список только моих задач с фильтрами",
)
async def list_my_tasks(
    filters: TaskFiltersDeps,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
) -> TasksOut:
    return await service.list_my_tasks(
        user=user,
        filters=filters,
    )


@router.get(
    "/all",
    response_model=TasksOut,
    summary="Список всех задач с фильтрами",
)
async def list_all_tasks(
    filters: TaskFiltersDeps,
    service: TaskServiceDeps,
    user: ActiveUserDeps,
    user_ids: Annotated[
        CsvIntList | None,
        Query(description="ID исполнителей (OR)", explode=False),
    ] = None,
) -> TasksOut:
    return await service.list_tasks(
        user=user,
        filters=filters,
        user_ids=user_ids,
    )


@router.get("/filters/assignees", response_model=list[UserShortOut])
async def list_filter_assignees(
    user: ActiveUserDeps,
    service: TaskServiceDeps,
):
    return await service.get_filter_assignees(user)


@router.get("/filters/tags", response_model=list[GithubLabelOut])
async def list_filter_tags(
    user: ActiveUserDeps,
    service: TaskServiceDeps,
):
    return await service.get_filter_tags(user)


@router.get("/{task_id}", response_model=TaskOut, summary="Task details")
async def get_task(
    task_id: int,
    user: ActiveUserDeps,
    service: TaskServiceDeps,
) -> TaskOut:
    return await service.get_task(task_id, user)


@router.get("/{task_id}/activity", response_model=list[TaskActivityOut])
async def list_task_activity(
    task_id: int, user: ActiveUserDeps, service: TaskServiceDeps
):
    """Return history and comments for an accessible task."""
    return await service.list_activity(task_id, user)


@router.post("/{task_id}/comments", status_code=204)
async def add_task_comment(
    task_id: int,
    dto: TaskCommentRequest,
    user: ActiveUserDeps,
    service: TaskServiceDeps,
) -> None:
    """Add a comment on an accessible task."""
    await service.add_comment(task_id, user, dto.text)


@router.post("/{task_id}/estimation-failed", status_code=204)
async def mark_estimation_failed(
    task_id: int, user: ActiveUserDeps, service: TaskServiceDeps
) -> None:
    """Flag an incorrect estimate for an accessible task (OWNER only)."""
    await service.mark_estimation_failed(task_id, user)


@router.delete("/{task_id}/estimation-failed", status_code=204)
async def clear_estimation_failed(
    task_id: int, user: ActiveUserDeps, service: TaskServiceDeps
) -> None:
    """Clear the estimate flag for an accessible task (OWNER only)."""
    await service.mark_estimation_failed(task_id, user, failed=False)
