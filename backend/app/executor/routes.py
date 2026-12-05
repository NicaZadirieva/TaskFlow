import logging

from fastapi import APIRouter, HTTPException, Query

from app.executor.schema import (
    AddHoursToExecutorRequest,
    AddHoursToExecutorResponse,
    CorrectHoursEntryRequest,
    CreateExecutorRequest,
    CreateExecutorResponse,
    ExecutorListOut,
    ExecutorOut,
    HoursEntryRequest,
    OwnerChangeAssigneeHoursRequest,
    OwnerChangeAssigneeHoursResponse,
    ReassignedUserTaskRequest,
    ReassignedUserTaskResponse,
    RemoveUserFromTaskRequest,
    RemoveUserFromTaskResponse,
    create_executor_response,
    removed_executor_response,
)
from app.executor.service import (
    ExecutorServiceDeps,
    can_add_assignee_hours,
    get_assignment_hours_response,
)
from app.overtime.schema import AssignmentScheduleRequest
from app.planned_hours.routes import router as planned_hours_router
from app.task.access import ActiveUserDeps, TaskAccessDeps
from app.user.service import UserServiceDeps

router = APIRouter(prefix="/v1/executor", tags=["Executors"])
router.include_router(planned_hours_router)
logger = logging.getLogger(__name__)


@router.put("/work-schedule", status_code=204)
async def change_work_schedule(
    dto: AssignmentScheduleRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    """Let the owner override local working hours for an accessible assignment."""
    access.require_owner()
    await access.require_task(dto.task_id)
    await service.change_work_schedule(current_user.tenant_id, dto)


@router.put("/hours/{event_id}/permission", status_code=204)
async def permit_hours_edit(
    event_id: int,
    dto: HoursEntryRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    """Allow the assignee to correct one hours entry after owner approval."""
    access.require_owner()
    await access.require_task(dto.task_id)
    await service.permit_hours_edit(dto.task_id, event_id, current_user)


@router.put("/hours/{event_id}/correction", status_code=204)
async def correct_hours_entry(
    event_id: int,
    dto: CorrectHoursEntryRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    """Correct the caller's approved hours entry within an accessible task."""
    await access.require_task(dto.task_id)
    await service.correct_hours_entry(
        dto.task_id, event_id, dto.hours, current_user, dto.local_started_at
    )


# ---------- ADD HOURS -------


@router.put(
    "/hours/add",
    response_model=AddHoursToExecutorResponse,
    status_code=200,
    summary="Добавить время выполнения задачи (в часах)",
)
async def add_hours_to_executor(
    dto: AddHoursToExecutorRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    if not can_add_assignee_hours(current_user, dto.user_id):
        raise HTTPException(403, "Cannot add hours for this assignee")
    await access.require_task(dto.task_id)
    executor = await service.add_hours_to_task(
        current_user.tenant_id, dto, actor_id=current_user.id
    )
    return await get_assignment_hours_response(
        service, executor, dto.task_id, dto.user_id, current_user.tenant_id
    )


# TODO: не используется фронтендом
@router.put(
    "/admin/hours/change",
    response_model=OwnerChangeAssigneeHoursResponse,
    status_code=200,
    summary="Изменить время выполнения задачи (в часах)",
)
async def change_hours_to_executor(
    dto: OwnerChangeAssigneeHoursRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    access.require_owner()
    await access.require_task(dto.task_id)
    executor = await service.update_planned_hours(current_user.tenant_id, dto)
    if executor is None:
        raise HTTPException(404, "Executor not exists")
    totals = await get_assignment_hours_response(
        service, executor, dto.task_id, dto.user_id, current_user.tenant_id
    )
    return OwnerChangeAssigneeHoursResponse.model_validate(totals.model_dump())


# --------- CREATE -----------


@router.post(
    "/create",
    response_model=CreateExecutorResponse,
    status_code=201,
    summary="Назначить пользователя на задачу",
)
async def create_executor(
    dto: CreateExecutorRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> CreateExecutorResponse:
    access.require_owner()
    await access.require_task(dto.task_id)
    executor, user = await service.create_executor(
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,
        dto=dto,
    )
    return create_executor_response(executor, user)


# -------- Soft Delete User (removed=True) ------------


@router.post(
    "/remove",
    response_model=RemoveUserFromTaskResponse,
    summary="Снять пользователя с задачи (soft-delete)",
    status_code=200,
)
async def remove_user_from_task(
    dto: RemoveUserFromTaskRequest,
    service: ExecutorServiceDeps,
    user_service: UserServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> RemoveUserFromTaskResponse:
    access.require_owner()
    await access.require_task(dto.task_id)
    executor = await service.remove_user_from_task(
        actor_id=current_user.id,
        tenant_id=current_user.tenant_id,
        dto=dto,
    )
    user = await user_service.get_user(executor.user_id)

    return removed_executor_response(executor, user)


# --------- Reassigned User (removed=False) ----------
@router.post(
    "/reassign",
    response_model=ReassignedUserTaskResponse,
    summary="Вернуть пользователя на задачу",
)
async def reassign_user_to_task(
    dto: ReassignedUserTaskRequest,
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> ReassignedUserTaskResponse:
    access.require_owner()
    await access.require_task(dto.task_id)
    executor = await service.reassign_user_to_task(
        actor_id=current_user.id,
        tenant_id=current_user.tenant_id,
        dto=dto,
    )
    return ReassignedUserTaskResponse(
        id=executor.id, user_id=executor.user_id, task_id=executor.task_id
    )


@router.get(
    "/executors",
    response_model=ExecutorListOut,
    summary="Исполнители, у которых есть задачи",
)
async def get_executors(
    service: ExecutorServiceDeps,
    current_user: ActiveUserDeps,
    only_active: bool = Query(True),
) -> ExecutorListOut:
    users = await service.get_executors(current_user, only_active=only_active)
    return ExecutorListOut(
        items=[ExecutorOut.model_validate(u) for u in users],
    )
