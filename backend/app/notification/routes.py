from fastapi import APIRouter

from app.notification.schema import NotificationOut
from app.notification.service import NotificationServiceDeps
from app.task.access import ActiveUserDeps

router = APIRouter(prefix="/v1/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationOut])
async def list_notifications(
    service: NotificationServiceDeps, user: ActiveUserDeps
) -> list[NotificationOut]:
    """Return durable notifications belonging to the authenticated owner."""
    return await service.list_for_owner(user)


@router.post("/{notification_id}/read", status_code=204)
async def mark_notification_read(
    notification_id: int,
    service: NotificationServiceDeps,
    user: ActiveUserDeps,
) -> None:
    """Mark one notification owned by the authenticated owner as read."""
    await service.mark_read(user, notification_id)
