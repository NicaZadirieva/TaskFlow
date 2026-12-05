import asyncio
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import HTTPException

from app.executor.repository import QualificationRepository
from app.executor.service import ExecutorService
from app.user.models import TenantRole


def setup_entry(allowed=True, role=TenantRole.TEAM, user_id=7):
    repo = Mock()
    entry = SimpleNamespace(
        id=8,
        details={
            "assignment_id": 4,
            "user_id": 7,
            "hours": "2.00",
            "edit_allowed": allowed,
            "approved_by": 9,
        },
    )
    assignment = SimpleNamespace(
        id=4, hours=Decimal("5.00"), removed=False, is_active=True
    )
    repo.get_hours_entry = AsyncMock(return_value=entry)
    repo.get_by_task_and_user = AsyncMock(return_value=assignment)
    repo.save = AsyncMock()
    repo.db_session.commit = AsyncMock()
    repo.db_session.rollback = AsyncMock()
    user = SimpleNamespace(id=user_id, tenant_id=3, role=role)
    return (
        ExecutorService(repo, QualificationRepository(repo.db_session), Mock(), Mock()),
        repo,
        entry,
        assignment,
        user,
    )


def test_correction_updates_total_consumes_permission_and_records_audit():
    svc, repo, entry, assignment, user = setup_entry()
    asyncio.run(svc.correct_hours_entry(1, 8, Decimal("1.50"), user))
    assert assignment.hours == Decimal("4.50")
    assert entry.details["hours"] == "1.50"
    assert entry.details["edit_allowed"] is False
    event = repo.db_session.add.call_args.args[0]
    assert (event.tenant_id, event.actor_id, event.kind) == (3, 7, "hours_corrected")
    assert event.details == {
        "entry_id": 8,
        "user_id": 7,
        "from": "2.00",
        "to": "1.50",
        "approved_by": 9,
    }
    repo.get_by_task_and_user.assert_awaited_once_with(
        1, 7, 3, for_update=True, assignment_id=4
    )
    repo.get_hours_entry.assert_awaited_with(8, 1, 3, for_update=True)
    repo.save.assert_awaited_once_with(assignment)
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.correct_hours_entry(1, 8, Decimal(1), user))
    assert error.value.status_code == 403


def test_correction_uses_locked_entry_and_normalizes_assignment_id():
    svc, repo, entry, assignment, user = setup_entry()
    entry.details["assignment_id"] = str(assignment.id)
    asyncio.run(svc.correct_hours_entry(1, 8, Decimal("2.00"), user))
    repo.get_hours_entry.assert_awaited_once_with(8, 1, 3, for_update=True)
    assert assignment.hours == Decimal("5.00")


def test_correction_defaults_missing_entry_hours_to_zero():
    svc, repo, entry, assignment, user = setup_entry()
    entry.details.pop("hours")
    asyncio.run(svc.correct_hours_entry(1, 8, Decimal("2.00"), user))
    assert assignment.hours == Decimal("7.00")
    assert repo.db_session.add.call_args.args[0].details["from"] == "0"


@pytest.mark.parametrize(
    "allowed,role,user_id",
    [
        (False, TenantRole.TEAM, 7),
        (True, TenantRole.TEAM, 10),
        (True, TenantRole.CLIENT, 7),
        (True, TenantRole.OWNER, 10),
    ],
)
def test_forbidden_correction_does_not_save(allowed, role, user_id):
    svc, repo, _, _, user = setup_entry(allowed, role, user_id)
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.correct_hours_entry(1, 8, Decimal(1), user))
    assert error.value.status_code == 403
    repo.save.assert_not_awaited()


def test_only_owner_can_grant_scoped_permission():
    svc, repo, entry, _, user = setup_entry(False, TenantRole.OWNER)
    asyncio.run(svc.permit_hours_edit(1, 8, user))
    assert entry.details["edit_allowed"] is True
    assert entry.details["approved_by"] == user.id
    repo.get_hours_entry.assert_awaited_once_with(8, 1, 3, for_update=True)
    user.role = TenantRole.TEAM
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.permit_hours_edit(1, 8, user))
    assert error.value.status_code == 403


def test_missing_entry_is_not_corrected():
    svc, repo, _, _, user = setup_entry()
    repo.get_hours_entry.return_value = None
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.correct_hours_entry(1, 8, Decimal(1), user))
    assert error.value.status_code == 404
    repo.save.assert_not_awaited()


@pytest.mark.parametrize(
    "removed,active,total", [(True, True, "5"), (False, False, "5"), (False, True, "0")]
)
def test_invalid_assignment_or_total_does_not_save(removed, active, total):
    svc, repo, _, assignment, user = setup_entry()
    assignment.removed = removed
    assignment.is_active = active
    assignment.hours = Decimal(total)
    with pytest.raises(HTTPException) as error:
        asyncio.run(svc.correct_hours_entry(1, 8, Decimal(1), user))
    assert error.value.status_code == (404 if removed or not active else 409)
    repo.save.assert_not_awaited()


def test_hours_entry_query_locks_and_scopes_by_tenant_task_and_kind():
    from sqlalchemy.dialects import postgresql

    from app.executor.repository import ExecutorRepository

    session = Mock(scalar=AsyncMock(return_value=None))
    asyncio.run(ExecutorRepository(session).get_hours_entry(8, 1, 3, for_update=True))
    stmt = session.scalar.call_args.args[0]
    compiled = stmt.compile(dialect=postgresql.dialect())
    assert set(compiled.params.values()) == {8, 1, 3, "hours_added"}
    assert "task_activity.tenant_id =" in str(compiled)
    assert "task_activity.task_id =" in str(compiled)
    assert "FOR UPDATE" in str(compiled)
    assert stmt.get_execution_options()["populate_existing"] is True


@pytest.mark.parametrize("previous_start", [None, "2026-11-16T09:00:00"])
def test_correction_changes_start_and_recalculates_overtime(previous_start):
    svc, repo, entry, assignment, user = setup_entry()
    if previous_start:
        entry.details["local_started_at"] = previous_start
    repo.lock_work_tasks = AsyncMock()
    repo.db_session.flush = AsyncMock()
    start = datetime.fromisoformat("2026-11-17T10:30:00")
    with patch(
        "app.executor.service.mark_overtime_estimates", new_callable=AsyncMock
    ) as recalculate:
        asyncio.run(svc.correct_hours_entry(1, 8, Decimal("2.00"), user, start))
        recalculate.assert_awaited_once_with(repo, 7, 3, 7)
    assert assignment.hours == Decimal("5.00")
    assert entry.details["local_started_at"] == start.isoformat()
    assert entry.details["edit_allowed"] is False
    audit = repo.db_session.add.call_args.args[0]
    assert audit.details["from_local_started_at"] == previous_start
    assert audit.details["local_started_at"] == start.isoformat()
    repo.lock_work_tasks.assert_awaited_once_with(3, 7)


def test_correction_with_new_start_rejects_more_than_one_day():
    svc, repo, entry, _, user = setup_entry()
    repo.lock_work_tasks = AsyncMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(
            svc.correct_hours_entry(
                1, 8, Decimal(25), user, datetime.fromisoformat("2026-11-17T00:00:00")
            )
        )
    assert error.value.status_code == 422
    assert entry.details["edit_allowed"] is True
    repo.save.assert_not_awaited()


@pytest.mark.parametrize("start", ["invalid", "2026-11-17T10:30:00Z"])
def test_correction_rejects_invalid_or_timezone_aware_start(start):
    from pydantic import ValidationError

    from app.executor.schema import CorrectHoursEntryRequest

    with pytest.raises(ValidationError):
        CorrectHoursEntryRequest(task_id=1, hours="2", local_started_at=start)
