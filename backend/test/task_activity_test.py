import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.task.models import TaskActivity
from app.task.repository import TaskRepository
from app.task.service import TaskService
from app.user.models import TenantRole


def service(role=TenantRole.OWNER):
    user = SimpleNamespace(id=7, tenant_id=3, role=role)
    repo = Mock()
    repo.get_by_id = AsyncMock(return_value=SimpleNamespace(id=1))
    repo.list_activity = AsyncMock(return_value=[])
    repo.db_session.commit = AsyncMock()
    return TaskService(repo, Mock(), Mock(), Mock()), repo, user


def test_comment_is_trimmed_and_scoped():
    svc, repo, user = service()
    asyncio.run(svc.add_comment(1, user, "  hello  "))
    event = repo.db_session.add.call_args.args[0]
    assert isinstance(event, TaskActivity)
    assert (event.task_id, event.tenant_id, event.actor_id) == (1, 3, 7)
    assert event.details == {"text": "hello"}
    repo.db_session.commit.assert_awaited_once()


@pytest.mark.parametrize("text", ["", "  ", "\n\t"])
def test_empty_comment_is_rejected(text):
    svc, repo, user = service()
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.add_comment(1, user, text))
    assert error.value.status_code == 422
    repo.db_session.add.assert_not_called()


@pytest.mark.parametrize("operation", ["comment", "history"])
def test_inaccessible_task_has_no_activity(operation):
    svc, repo, user = service()
    repo.get_by_id.return_value = None
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            svc.add_comment(1, user, "hello")
            if operation == "comment"
            else svc.list_activity(1, user)
        )
    assert error.value.status_code == 404
    repo.db_session.add.assert_not_called()
    repo.list_activity.assert_not_awaited()


def test_client_history_hides_backlog():
    svc, repo, user = service(TenantRole.CLIENT)
    repo.list_activity.return_value = [
        (
            SimpleNamespace(
                id=i,
                actor_id=7,
                kind="status",
                details={"from": old, "to": new},
                created_at=datetime.now(UTC),
            ),
            "Owner",
        )
        for i, old, new in [
            (1, None, "BACKLOG"),
            (2, "BACKLOG", "OPEN"),
            (3, "OPEN", "DONE"),
        ]
    ]
    events = asyncio.run(svc.list_activity(1, user))
    assert [event.id for event in events] == [3]


def test_history_query_scopes_task_and_tenant():
    _svc, _, user = service(TenantRole.CLIENT)
    session = Mock()
    session.execute = AsyncMock(return_value=Mock(all=Mock(return_value=[])))
    asyncio.run(TaskRepository(session).list_activity(42, user))
    query = session.execute.call_args.args[0].compile(dialect=postgresql.dialect())
    assert "task_activity.tenant_id =" in str(query)
    assert "project.client_id =" in str(query)
    assert 42 in query.params.values()
    assert 3 in query.params.values()


@pytest.mark.parametrize(
    "kind,reason",
    [("assigned", None), ("removed", "Vacation"), ("reassigned", "Returned")],
)
def test_assignment_event_is_staged_with_actor_role_and_reason(kind, reason):
    from app.executor.service import ExecutorService

    repo = Mock()
    executor = SimpleNamespace(task_id=4, tenant_id=3, user_id=9, role_in_task="QA")
    ExecutorService(repo, Mock(), Mock(), Mock()).record_assignment(executor, 7, kind, reason)
    event = repo.db_session.add.call_args.args[0]
    assert (event.task_id, event.tenant_id, event.actor_id, event.kind) == (
        4,
        3,
        7,
        kind,
    )
    assert event.details == {"user_id": 9, "role": "QA", "reason": reason}
    repo.db_session.commit.assert_not_called()


@pytest.mark.parametrize("role", [TenantRole.OWNER])
def test_failed_estimation_records_event_once(role):
    svc, repo, user = service(role)
    task = SimpleNamespace(id=1, estimation_failed=False)
    repo.get_by_id.return_value = task
    repo.save = AsyncMock()
    asyncio.run(svc.mark_estimation_failed(1, user))
    assert task.estimation_failed is True
    event = repo.db_session.add.call_args.args[0]
    assert (event.task_id, event.tenant_id, event.actor_id, event.kind) == (
        1,
        3,
        7,
        "estimation_failed",
    )
    assert event.details == {}
    repo.get_by_id.assert_awaited_with(1, user, for_update=True)
    repo.save.assert_awaited_once_with(task, commit=False)
    repo.db_session.commit.assert_awaited_once()
    asyncio.run(svc.mark_estimation_failed(1, user))
    repo.db_session.add.assert_called_once()
    repo.db_session.commit.assert_awaited_once()


@pytest.mark.parametrize("role", [TenantRole.CLIENT, TenantRole.TEAM])
@pytest.mark.parametrize("failed", [True, False])
def test_non_owner_cannot_change_failed_estimation(role, failed):
    svc, repo, user = service(role)
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.mark_estimation_failed(1, user, failed=failed))
    assert error.value.status_code == 403
    repo.get_by_id.assert_not_awaited()
    repo.db_session.add.assert_not_called()


def test_failed_estimation_requires_accessible_task():
    svc, repo, user = service(TenantRole.OWNER)
    repo.get_by_id.return_value = None
    repo.db_session.rollback = AsyncMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.mark_estimation_failed(1, user))
    assert error.value.status_code == 404
    repo.db_session.add.assert_not_called()
    repo.db_session.commit.assert_not_awaited()


def test_failed_estimation_rolls_back_on_error():
    svc, repo, user = service()
    repo.get_by_id.return_value = SimpleNamespace(id=1, estimation_failed=False)
    repo.save = AsyncMock(side_effect=RuntimeError("storage failure"))
    repo.db_session.rollback = AsyncMock()
    with pytest.raises(RuntimeError):
        asyncio.run(svc.mark_estimation_failed(1, user))
    repo.db_session.rollback.assert_awaited_once()
    repo.db_session.commit.assert_not_awaited()
