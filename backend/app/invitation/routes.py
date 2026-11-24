from fastapi import APIRouter

from app.invitation.schema import (
    AcceptTaskInvitationRequest,
    InviteToTaskRequest,
    InviteToTaskResponse,
)
from app.invitation.service import InvitationServiceDeps
from app.task.access import ActiveUserDeps, TaskAccessDeps

router = APIRouter(prefix="/v1/invitation", tags=["Invitations"])


@router.post("/task", response_model=InviteToTaskResponse)
async def invite_to_task(
    dto: InviteToTaskRequest,
    service: InvitationServiceDeps,
    current_user: ActiveUserDeps,
    access: TaskAccessDeps,
) -> InviteToTaskResponse:
    """Allow owners to invite an executor to an accessible task by email."""
    access.require_owner()
    await access.require_task(dto.task_id)
    return InviteToTaskResponse(status=await service.invite(dto, current_user))


@router.post("/accept", status_code=204)
async def accept_invitation(
    dto: AcceptTaskInvitationRequest, service: InvitationServiceDeps
):
    """Register the email verified by the single-use link and assign its task."""
    await service.accept(dto)
