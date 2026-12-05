import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.executor.schema import CreateExecutorRequest
from app.executor.service import ExecutorServiceDeps
from app.invitation.mail import send_invitation
from app.invitation.models import TaskInvitation
from app.invitation.repository import InvitationRepoDeps
from app.invitation.schema import AcceptTaskInvitationRequest, InviteToTaskRequest
from app.shared.settings import settings
from app.user.models import TenantRole, User
from app.user.security import get_hashed_password


def hash_token(token: str) -> str:
    """Hash a bearer token so database access does not expose registration links."""
    return hashlib.sha256(token.encode()).hexdigest()


class InvitationService:
    def __init__(self, repo: InvitationRepoDeps, executors: ExecutorServiceDeps):
        self.repo = repo
        self.executors = executors

    async def invite(
        self, dto: InviteToTaskRequest, actor: User
    ) -> Literal["assigned", "invited"]:
        """Assign eligible members or email a seven-day registration link to new users."""
        if actor.role != TenantRole.OWNER or not actor.is_active:
            raise HTTPException(403, "Owner access required")
        task = await self.executors.executor_repo.get_task_for_update(
            dto.task_id, actor.tenant_id
        )
        if task is None:
            raise HTTPException(404, "Task not found")
        email = str(dto.email).lower()
        user = await self.repo.get_user(email, actor.tenant_id)
        if user is not None:
            if (
                user.tenant_id != actor.tenant_id
                or not user.is_active
                or user.role == TenantRole.CLIENT
            ):
                raise HTTPException(409, "Email is not available for assignment")
            await self.executors.create_executor(
                actor.id,
                actor.tenant_id,
                CreateExecutorRequest(
                    task_id=task.id,
                    login=user.login,
                    role_in_task=dto.role_in_task,
                    hours=0,
                    planned=dto.planned,
                ),
            )
            return "assigned"
        if (
            not settings.SMTP_HOST
            or not settings.SMTP_FROM
            or not settings.FRONTEND_URL
        ):
            raise HTTPException(503, "Invitation email is not configured")
        invitation = await self.repo.get_pending(task.id, email)
        token = secrets.token_urlsafe(32)
        if invitation is None:
            invitation = TaskInvitation(
                task_id=task.id, tenant_id=actor.tenant_id, email=email
            )
            self.repo.session.add(invitation)
        invitation.invited_by = actor.id
        invitation.role_in_task = dto.role_in_task
        invitation.planned = dto.planned
        invitation.token_hash = hash_token(token)
        invitation.expires_at = datetime.now(UTC) + timedelta(days=7)
        invitation.accepted_at = None
        try:
            await self.repo.session.flush()
            await run_in_threadpool(send_invitation, email, token)
            await self.repo.session.commit()
        except Exception as exc:
            await self.repo.session.rollback()
            raise HTTPException(
                503, "Could not deliver invitation; please retry"
            ) from exc
        return "invited"

    async def accept(self, dto: AcceptTaskInvitationRequest) -> None:
        """Atomically register a team member and consume a valid invitation; reject reuse."""
        session = self.repo.session
        try:
            token_hash = hash_token(dto.token)
            invitation = await self.repo.get_by_token(token_hash, for_update=False)
            if invitation is None:
                raise HTTPException(410, "Invitation is invalid or expired")
            # Use the same lock order as resend to avoid task/invitation deadlocks.
            task = await self.executors.executor_repo.get_task_for_update(
                invitation.task_id, invitation.tenant_id
            )
            if task is None:
                raise HTTPException(410, "Invitation is no longer available")
            invitation = await self.repo.get_by_token(token_hash)
            if invitation is None or invitation.accepted_at is not None:
                raise HTTPException(410, "Invitation is invalid or expired")
            expires = invitation.expires_at.replace(tzinfo=UTC)
            if expires <= datetime.now(UTC):
                raise HTTPException(410, "Invitation is invalid or expired")
            # TODO: не использовать такие конструкции - должна быть одна вложенность
            actor = await self.executors.user_repo.get_by_id(invitation.invited_by)
            if (
                actor is None
                or not actor.is_active
                or actor.role != TenantRole.OWNER
                or actor.tenant_id != invitation.tenant_id
            ):
                raise HTTPException(410, "Invitation is no longer available")
            if (
                await self.repo.get_user(invitation.email, invitation.tenant_id)
                is not None
            ):
                raise HTTPException(
                    409, "Account already exists; ask the owner to assign it"
                )
            name = dto.name.strip()
            if not name or len(dto.password.encode()) > 72:
                raise HTTPException(422, "Invalid name or password")
            user = User(
                login=f"invited_{secrets.token_hex(16)}",
                name=name,
                email=invitation.email,
                tenant_id=invitation.tenant_id,
                role=TenantRole.TEAM,
                password_hash=get_hashed_password(dto.password),
            )
            session.add(user)
            invitation.accepted_at = datetime.now(UTC)
            await session.flush()
            # TODO: не использовать такие конструкции - должна быть одна вложенность
            await self.executors.create_executor(
                actor.id,
                invitation.tenant_id,
                CreateExecutorRequest(
                    task_id=invitation.task_id,
                    login=user.login,
                    role_in_task=invitation.role_in_task,
                    hours=0,
                    planned=invitation.planned,
                ),
            )
        except IntegrityError as exc:
            await session.rollback()
            raise HTTPException(
                409, "Account already exists; ask the owner to assign it"
            ) from exc
        except Exception:
            await session.rollback()
            raise


InvitationServiceDeps = Annotated[InvitationService, Depends(InvitationService)]
