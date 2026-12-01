import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.user.models import TenantRole
from app.user.schema import CreateUserRequest, UpdateUserRequest, users_response
from app.user.service import UserService


@pytest.mark.parametrize("schema", [CreateUserRequest, UpdateUserRequest])
@pytest.mark.parametrize(
    "qualifications",
    [
        [{"level": 3}],
        [{"role": " ", "level": 3}],
        [{"role": "Backend"}],
        [{"role": "Backend", "level": None}],
        [{"role": "Backend", "level": True}],
        [{"role": "Backend", "level": 6}],
        [{"role": "Backend", "level": 0}],
        [{"role": "Backend", "level": 2}, {"role": " Backend ", "level": 4}],
    ],
)
def test_rejects_unpaired_or_ambiguous_qualifications(schema, qualifications):
    with pytest.raises(ValidationError):
        schema(
            login="worker",
            password="secret",
            tenant_id=1,
            is_active=True,
            name="Worker",
            email="worker@example.com",
            role="TEAM",
            qualifications=qualifications,
        )


@pytest.mark.parametrize("schema", [CreateUserRequest, UpdateUserRequest])
def test_rejects_legacy_level_without_working_role(schema):
    with pytest.raises(ValidationError):
        schema(
            login="worker",
            password="secret",
            tenant_id=1,
            is_active=True,
            name="Worker",
            email="worker@example.com",
            role="TEAM",
            qualification_level=4,
        )


def test_update_preserves_replaces_and_clears_role_qualifications():
    async def scenario():
        target = SimpleNamespace(
            id=2,
            tenant_id=1,
            role=TenantRole.TEAM,
            qualifications=[{"role": "Backend", "level": 4}],
            qualification_level=5,
        )
        repo = AsyncMock()
        repo.get_by_id.return_value = target
        repo.get_by_email.return_value = None
        service = UserService(repo, AsyncMock())
        owner = SimpleNamespace(role=TenantRole.OWNER, is_active=True, tenant_id=1)
        values = {
            "name": "Worker",
            "email": "worker@example.com",
            "role": "TEAM",
            "is_active": True,
        }
        await service.update(2, UpdateUserRequest(**values), owner)
        assert target.qualifications == [{"role": "Backend", "level": 4}]
        await service.update(
            2,
            UpdateUserRequest(
                **values,
                qualifications=[
                    {"role": " Backend ", "level": 2},
                    {"role": "QA", "level": 5},
                ],
            ),
            owner,
        )
        assert target.qualifications == [
            {"role": "Backend", "level": 2},
            {"role": "QA", "level": 5},
        ]
        assert target.qualification_level is None
        await service.update(2, UpdateUserRequest(**values, qualifications=[]), owner)
        assert target.qualifications == []

    asyncio.run(scenario())


@pytest.mark.parametrize("role", [TenantRole.TEAM, TenantRole.CLIENT])
def test_user_response_exposes_role_levels_without_legacy_scalar(role):
    user = SimpleNamespace(
        id=2,
        tenant_id=1,
        login="worker",
        name="Worker",
        email="worker@example.com",
        role=role,
        is_active=True,
        hourly_rate=100,
        qualifications=[{"role": "Backend", "level": 4}, {"role": "QA", "level": 2}],
        qualification_level=5,
    )
    result = users_response([user]).model_dump()["users"][0]
    assert result["qualifications"] == (
        [] if role == TenantRole.CLIENT else user.qualifications
    )
    assert "qualification_level" not in result
