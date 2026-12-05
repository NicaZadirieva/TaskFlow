import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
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

INVITATION_TTL_DAYS = 7
InvitationStatus = Literal["assigned", "invited"]


def hash_token(token: str) -> str:
    """Hash a bearer token so database access does not expose registration links."""
    return hashlib.sha256(token.encode()).hexdigest()


def _generate_invitation_token() -> str:
    return secrets.token_urlsafe(32)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _normalize_email(email: str) -> str:
    return email.lower()


def _is_valid_assignee(user: User, tenant_id: int) -> bool:
    return (
        user.tenant_id == tenant_id
        and user.is_active
        and user.role != TenantRole.CLIENT
    )


def _is_invitation_email_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM and settings.FRONTEND_URL)


def _is_valid_inviter(actor: User | None, tenant_id: int) -> bool:
    return (
        actor is not None
        and actor.is_active
        and actor.role == TenantRole.OWNER
        and actor.tenant_id == tenant_id
    )


def _validate_new_account(dto: AcceptTaskInvitationRequest) -> str:
    name = dto.name.strip()
    if not name or len(dto.password.encode()) > 72:
        raise HTTPException(422, "Invalid name or password")
    return name


class InvitationService:
    """Coordinates invitation operations; callers commit successful acceptance."""

    def __init__(self, repo: InvitationRepoDeps, executors: ExecutorServiceDeps):
        self.repo = repo
        self.executors = executors

    async def invite(
        self, dto: InviteToTaskRequest, actor: User
    ) -> InvitationStatus:
        """Assign eligible members or email a seven-day registration link to new users."""
        self._ensure_owner(actor)
        task = await self._lock_task_for_invitation(dto.task_id, actor.tenant_id)
        email = _normalize_email(str(dto.email))
        user = await self.repo.get_user(email, actor.tenant_id)
        if user is None:
            result = await self._invite_by_email(email, task.id, dto, actor)
        else:
            self._ensure_existing_member_is_assignable(user, actor.tenant_id)
            result = await self._assign_existing_member(user, task.id, dto, actor)
        return result

    async def accept(self, dto: AcceptTaskInvitationRequest) -> None:
        """Atomically register a team member and consume a valid invitation; reject reuse."""
        try:
            await self._accept_flow(dto)
        except IntegrityError as exc:
            await self.repo.session.rollback()
            raise HTTPException(
                409, "Account already exists; ask the owner to assign it"
            ) from exc
        except Exception:
            await self.repo.session.rollback()
            raise

    def _ensure_owner(self, actor: User) -> None:
        if actor.role != TenantRole.OWNER or not actor.is_active:
            raise HTTPException(403, "Owner access required")

    async def _lock_task_for_invitation(self, task_id: int, tenant_id: int):
        task = await self.executors.executor_repo.get_task_for_update(
            task_id, tenant_id
        )
        if task is None:
            raise HTTPException(404, "Task not found")
        return task

    async def _assign_existing_member(
        self,
        user: User,
        task_id: int,
        dto: InviteToTaskRequest,
        actor: User,
    ) -> InvitationStatus:
        await self.executors.create_executor(
            actor.id,
            actor.tenant_id,
            _create_executor_request(task_id, user.login, dto.role_in_task, dto.planned),
        )
        return "assigned"

    def _ensure_existing_member_is_assignable(
        self, user: User, tenant_id: int
    ) -> None:
        if not _is_valid_assignee(user, tenant_id):
            raise HTTPException(409, "Email is not available for assignment")

    async def _invite_by_email(
        self,
        email: str,
        task_id: int,
        dto: InviteToTaskRequest,
        actor: User,
    ) -> InvitationStatus:
        self._ensure_invitation_email_configured()
        invitation = await self._create_or_replace_invitation(
            email, task_id, dto, actor
        )
        token = _generate_invitation_token()
        invitation.token_hash = hash_token(token)
        await self._send_invitation_and_commit(email, token)
        return "invited"

    def _ensure_invitation_email_configured(self) -> None:
        if not _is_invitation_email_configured():
            raise HTTPException(503, "Invitation email is not configured")

    async def _create_or_replace_invitation(
        self,
        email: str,
        task_id: int,
        dto: InviteToTaskRequest,
        actor: User,
    ) -> TaskInvitation:
        invitation = await self._find_pending_invitation(task_id, email)
        if invitation is None:
            invitation = self._create_invitation(task_id, email, actor.tenant_id)
        self._update_invitation(invitation, dto, actor)
        return invitation

    async def _find_pending_invitation(
        self, task_id: int, email: str
    ) -> TaskInvitation | None:
        return await self.repo.get_pending(task_id, email)

    def _build_invitation(
        self, task_id: int, tenant_id: int, email: str
    ) -> TaskInvitation:
        return TaskInvitation(task_id=task_id, tenant_id=tenant_id, email=email)

    def _create_invitation(
        self, task_id: int, email: str, tenant_id: int
    ) -> TaskInvitation:
        invitation = self._build_invitation(task_id, tenant_id, email)
        self.repo.session.add(invitation)
        return invitation

    def _update_invitation(
        self, invitation: TaskInvitation, dto: InviteToTaskRequest, actor: User
    ) -> None:
        invitation.invited_by = actor.id
        invitation.role_in_task = dto.role_in_task
        invitation.planned = dto.planned
        invitation.expires_at = _utcnow() + timedelta(days=INVITATION_TTL_DAYS)
        invitation.accepted_at = None

    async def _send_invitation_and_commit(self, email: str, token: str) -> None:
        """Commit after sending; delivery may succeed even if the following commit fails."""
        try:
            await self.repo.session.flush()
            await run_in_threadpool(send_invitation, email, token)
            await self.repo.session.commit()
        except Exception as exc:
            await self.repo.session.rollback()
            raise HTTPException(
                503, "Could not deliver invitation; please retry"
            ) from exc

    async def _accept_flow(self, dto: AcceptTaskInvitationRequest) -> None:
        name = _validate_new_account(dto)
        token_hash = hash_token(dto.token)
        invitation = await self._find_invitation_by_token(token_hash)
        await self._lock_invitation_task(invitation)
        invitation = await self._reload_locked_invitation(token_hash)
        self._validate_invitation_expiry(invitation)
        actor = await self._load_valid_inviter(invitation)
        await self._ensure_email_is_free(invitation)
        await self._register_and_assign_invited_user(invitation, actor, name, dto)

    async def _find_invitation_by_token(self, token_hash: str) -> TaskInvitation:
        invitation = await self.repo.get_by_token(token_hash, for_update=False)
        if invitation is None:
            raise HTTPException(410, "Invitation is invalid or expired")
        return invitation

    async def _lock_invitation_task(self, invitation: TaskInvitation) -> None:
        """Lock task before invitation, matching resend to prevent deadlocks."""
        task = await self.executors.executor_repo.get_task_for_update(
            invitation.task_id, invitation.tenant_id
        )
        if task is None:
            raise HTTPException(410, "Invitation is no longer available")

    async def _reload_locked_invitation(self, token_hash: str) -> TaskInvitation:
        invitation = await self.repo.get_by_token(token_hash)
        if invitation is None or invitation.accepted_at is not None:
            raise HTTPException(410, "Invitation is invalid or expired")
        return invitation

    def _validate_invitation_expiry(self, invitation: TaskInvitation) -> None:
        expires_at = invitation.expires_at.replace(tzinfo=UTC)
        if expires_at <= _utcnow():
            raise HTTPException(410, "Invitation is invalid or expired")

    async def _load_valid_inviter(self, invitation: TaskInvitation) -> User:
        actor = await self.executors.user_repo.get_by_id(invitation.invited_by)
        if not _is_valid_inviter(actor, invitation.tenant_id):
            raise HTTPException(410, "Invitation is no longer available")
        return actor

    async def _ensure_email_is_free(self, invitation: TaskInvitation) -> None:
        user = await self.repo.get_user(invitation.email, invitation.tenant_id)
        if user is not None:
            raise HTTPException(
                409, "Account already exists; ask the owner to assign it"
            )

    async def _register_and_assign_invited_user(
        self,
        invitation: TaskInvitation,
        actor: User,
        name: str,
        dto: AcceptTaskInvitationRequest,
    ) -> None:
        user = self._build_invited_user(invitation, name, dto.password)
        self.repo.session.add(user)
        invitation.accepted_at = _utcnow()
        await self.repo.session.flush()
        await self._assign_invited_user(invitation, actor, user)

    def _build_invited_user(
        self, invitation: TaskInvitation, name: str, password: str
    ) -> User:
        return User(
            login=f"invited_{secrets.token_hex(16)}",
            name=name,
            email=invitation.email,
            tenant_id=invitation.tenant_id,
            role=TenantRole.TEAM,
            password_hash=get_hashed_password(password),
            qualifications=[{"role": invitation.role_in_task, "level": 1}],
        )

    async def _assign_invited_user(
        self, invitation: TaskInvitation, actor: User, user: User
    ) -> None:
        await self.executors.create_executor(
            actor.id,
            invitation.tenant_id,
            _create_executor_request(
                invitation.task_id,
                user.login,
                invitation.role_in_task,
                invitation.planned,
            ),
        )


def _create_executor_request(
    task_id: int, login: str, role_in_task: str, planned: Decimal | None
) -> CreateExecutorRequest:
    return CreateExecutorRequest(
        task_id=task_id,
        login=login,
        role_in_task=role_in_task,
        hours=0,
        planned=planned,
    )


InvitationServiceDeps = Annotated[InvitationService, Depends(InvitationService)]
