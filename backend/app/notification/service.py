from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.notification.models import Notification
from app.notification.schema import NotificationOut
from app.shared.db import DbSessionDeps
from app.user.models import TenantRole, User


class NotificationService:
    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def list_for_owner(self, user: User) -> list[NotificationOut]:
        if user.role != TenantRole.OWNER:
            return []
        rows = await self.db_session.scalars(
            select(Notification)
            .where(
                Notification.owner_id == user.id,
                Notification.tenant_id == user.tenant_id,
            )
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        )
        return [NotificationOut.model_validate(row) for row in rows]

    async def mark_read(self, user: User, notification_id: int) -> None:
        notification = await self.db_session.scalar(
            select(Notification)
            .where(
                Notification.id == notification_id,
                Notification.owner_id == user.id,
                Notification.tenant_id == user.tenant_id,
            )
            .with_for_update()
        )
        if notification is None:
            raise HTTPException(404, "Notification not found")
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        if notification.view_at is None:
            notification.view_at = datetime.now(UTC)
        await self.db_session.commit()


def get_notification_service(db_session: DbSessionDeps) -> NotificationService:
    return NotificationService(db_session)


NotificationServiceDeps = Annotated[
    NotificationService, Depends(get_notification_service)
]
