from typing import Annotated

from fastapi import Depends
from sqlalchemy import func, select

from app.invitation.models import TaskInvitation
from app.shared.db import DbSessionDeps
from app.user.models import User


class InvitationRepository:
    def __init__(self, session: DbSessionDeps):
        self.session = session

    async def get_user(self, email: str, tenant_id: int) -> User | None:
        """Find an account case-insensitively within the invitation's tenant."""
        return await self.session.scalar(
            select(User).where(
                func.lower(User.email) == email, User.tenant_id == tenant_id
            )
        )

    async def get_pending(self, task_id: int, email: str) -> TaskInvitation | None:
        """Return the serialized invitation for a task and recipient."""
        return await self.session.scalar(
            select(TaskInvitation)
            .where(TaskInvitation.task_id == task_id, TaskInvitation.email == email)
            .with_for_update()
        )

    async def get_by_token(
        self, token_hash: str, for_update: bool = True
    ) -> TaskInvitation | None:
        """Lock an invitation so a registration link can only be consumed once."""
        statement = (
            select(TaskInvitation)
            .where(TaskInvitation.token_hash == token_hash)
            .execution_options(populate_existing=True)
        )
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)


InvitationRepoDeps = Annotated[InvitationRepository, Depends(InvitationRepository)]
