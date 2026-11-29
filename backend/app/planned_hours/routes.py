from fastapi import APIRouter

from app.planned_hours.schema import (
    DecideHoursRequest,
    HoursNotification,
    ProposeHoursRequest,
)
from app.planned_hours.service import PlannedHoursServiceDeps
from app.task.access import ActiveUserDeps, TaskAccessDeps

router = APIRouter(prefix="/planned-hours", tags=["Executors"])


@router.get("/notifications", response_model=list[HoursNotification])
async def notifications(service: PlannedHoursServiceDeps, user: ActiveUserDeps):
    """List estimates and review outcomes visible to the current user."""
    return await service.notifications(user)


@router.post("/{assignment_id}/dispute", status_code=204)
async def propose(
    assignment_id: int,
    dto: ProposeHoursRequest,
    service: PlannedHoursServiceDeps,
    user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    """Submit a personal estimate on an accessible task, or reject stale input."""
    await access.require_task(dto.task_id)
    await service.propose(assignment_id, dto, user)


@router.post("/{assignment_id}/decision", status_code=204)
async def decide(
    assignment_id: int,
    dto: DecideHoursRequest,
    service: PlannedHoursServiceDeps,
    user: ActiveUserDeps,
    access: TaskAccessDeps,
):
    """Accept a proposal or request a meeting; only tenant owners may decide."""
    access.require_owner()
    await access.require_task(dto.task_id)
    await service.decide(assignment_id, dto, user)
