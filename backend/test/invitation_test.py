from asyncio import run
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.invitation.models import TaskInvitation
from app.invitation.routes import router as invitation_router
from app.invitation.schema import AcceptTaskInvitationRequest
from app.invitation.service import (
    InvitationService,
    _normalize_email,
    _validate_new_account,
    hash_token,
)
from app.shared.settings import settings
from app.user.models import TenantRole, User
from app.user.security import verify_password
from test.task_executor_access_test import api  # noqa: F401


@pytest.fixture
def invitations(api, monkeypatch):  # noqa: F811
    client, actor, engine = api
    app = getattr(client.app, "app", client.app)
    app.include_router(invitation_router)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(settings, "SMTP_FROM", "taskflow@example.com")
    monkeypatch.setattr(settings, "FRONTEND_URL", "http://localhost:3000")
    delivery = Mock()
    monkeypatch.setattr("app.invitation.service.send_invitation", delivery)
    return client, actor, engine, delivery


def invite(client, email="new@example.com", task_id=1):
    return client.post(
        "/v1/invitation/task",
        json={
            "task_id": task_id,
            "email": email,
            "role_in_task": "Backend",
            "planned": 3,
        },
    )


def test_existing_member_assignment_and_duplicate(invitations):
    client, _, engine, delivery = invitations
    assert invite(client, "USER5@example.com", task_id=5).json() == {
        "status": "assigned"
    }
    assert invite(client, "user5@example.com", task_id=5).status_code == 409
    delivery.assert_not_called()
    with Session(engine) as session:
        assignment = session.scalar(
            select(Executor).where(Executor.task_id == 5, Executor.user_id == 5)
        )
        assert assignment.role_in_task == "Backend"
        assert assignment.planned == 3


@pytest.mark.parametrize(
    "actor_id, email, task_id, status",
    [
        (4, "new@example.com", 1, 403),
        (2, "new@example.com", 1, 403),
        (1, "new@example.com", 4, 404),
        (1, "user2@example.com", 1, 409),
        (1, "invalid", 1, 422),
    ],
)
def test_access_and_validation(invitations, actor_id, email, task_id, status):
    client, actor, _, delivery = invitations
    actor["id"] = actor_id
    assert invite(client, email, task_id).status_code == status
    delivery.assert_not_called()


def test_registration_assigns_once_and_preserves_scope(invitations):
    client, _, engine, delivery = invitations
    assert invite(client).json() == {"status": "invited"}
    token = delivery.call_args.args[1]
    with Session(engine) as session:
        saved = session.scalar(select(TaskInvitation))
        assert saved.token_hash == hash_token(token)
        assert saved.token_hash != token
    registration = {"token": token, "name": "New member", "password": "new-password"}
    assert client.post("/v1/invitation/accept", json=registration).status_code == 204
    assert client.post("/v1/invitation/accept", json=registration).status_code == 410
    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == "new@example.com"))
        assert user.tenant_id == 1
        assert user.role == TenantRole.TEAM
        assert verify_password("new-password", user.password_hash)
        assignment = session.scalar(select(Executor).where(Executor.user_id == user.id))
        assert assignment.task_id == 1
        assert assignment.tenant_id == 1
        assert assignment.hours == 0
        assert assignment.planned == 3


def test_foreign_email_can_register_separate_tenant_account(invitations):
    client, _, engine, delivery = invitations
    assert invite(client, "user6@example.com").json() == {"status": "invited"}
    token = delivery.call_args.args[1]
    response = client.post(
        "/v1/invitation/accept",
        json={"token": token, "name": "Member", "password": "new-password"},
    )
    assert response.status_code == 204
    with Session(engine) as session:
        users = session.scalars(
            select(User).where(User.email == "user6@example.com")
        ).all()
        assert {user.tenant_id for user in users} == {1, 2}
        local = next(user for user in users if user.tenant_id == 1)
        assignment = session.scalar(
            select(Executor).where(Executor.user_id == local.id)
        )
        assert assignment.tenant_id == 1
        assert assignment.task_id == 1


def test_resend_invalidates_old_token_and_expiration_prevents_registration(invitations):
    client, _, engine, delivery = invitations
    assert invite(client).status_code == 200
    old_token = delivery.call_args.args[1]
    assert invite(client).status_code == 200
    token = delivery.call_args.args[1]
    payload = {"name": "Member", "password": "new-password"}
    assert (
        client.post(
            "/v1/invitation/accept", json={**payload, "token": old_token}
        ).status_code
        == 410
    )
    with Session(engine) as session:
        session.scalar(select(TaskInvitation)).expires_at = datetime.now(
            UTC
        ) - timedelta(seconds=1)
        session.commit()
    assert (
        client.post(
            "/v1/invitation/accept", json={**payload, "token": token}
        ).status_code
        == 410
    )
    with Session(engine) as session:
        assert (
            session.scalar(select(User).where(User.email == "new@example.com")) is None
        )


def test_delivery_failure_is_not_reported_as_success(invitations):
    client, _, engine, delivery = invitations
    delivery.side_effect = OSError("SMTP unavailable")
    assert invite(client).status_code == 503
    with Session(engine) as session:
        assert session.scalar(select(TaskInvitation)) is None


def test_normalize_email_lowercases_address():
    assert _normalize_email("Member@Example.com") == "member@example.com"


@pytest.mark.parametrize(
    "name, password, expected_name",
    [("  Member  ", "long-enough-password", "Member")],
)
def test_validate_new_account_returns_trimmed_name(name, password, expected_name):
    dto = AcceptTaskInvitationRequest(
        token="t" * 32, name=name, password=password
    )
    assert _validate_new_account(dto) == expected_name


def test_validate_new_account_rejects_empty_trimmed_name():
    dto = AcceptTaskInvitationRequest(
        token="t" * 32, name="   ", password="long-enough-password"
    )
    with pytest.raises(HTTPException) as error:
        _validate_new_account(dto)
    assert error.value.status_code == 422


def test_accept_rolls_back_once_on_unexpected_error():
    session = Mock(rollback=AsyncMock())
    repo = Mock(session=session)
    service = InvitationService(repo, Mock())
    service._accept_flow = Mock(side_effect=RuntimeError("failure"))

    async def accept_invitation():
        with pytest.raises(RuntimeError, match="failure"):
            await service.accept(
                AcceptTaskInvitationRequest(
                    token="t" * 32, name="Member", password="long-enough-password"
                )
            )

    run(accept_invitation())

    session.rollback.assert_awaited_once()
