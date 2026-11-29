from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.shared import models  # noqa: F401
from app.user.jwt import create_access_token
from app.user.models import TenantRole
from app.user.routes import router
from app.user.security import get_hashed_password, verify_password
from app.user.service import UserService, get_user_service


@pytest.mark.parametrize(
    ("role", "active", "tenant", "status"),
    [
        (None, True, 1, 401),
        (TenantRole.CLIENT, True, 1, 403),
        (TenantRole.TEAM, True, 1, 403),
        (TenantRole.OWNER, False, 1, 403),
        (TenantRole.OWNER, True, 2, 404),
        (TenantRole.OWNER, True, 1, 204),
    ],
)
def test_password_change_access(role, active, tenant, status):
    actor = SimpleNamespace(id=10, role=role, is_active=active, tenant_id=1)
    target = SimpleNamespace(id=20, tenant_id=tenant, password_hash=get_hashed_password("old-password"))
    original_hash = target.password_hash
    repo = AsyncMock()
    repo.get_by_id.side_effect = lambda user_id: actor if user_id == 10 else target
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_user_service] = lambda: UserService(repo, AsyncMock())
    with TestClient(app) as client:
        if role is not None:
            client.cookies.set("jwt", create_access_token(10))
        response = client.patch("/v1/user/20/password", json={"new_password": "new-password"})
    assert response.status_code == status, response.text
    if status == 204:
        repo.save.assert_awaited_once_with(target)
        assert verify_password("new-password", target.password_hash)
        assert not verify_password("old-password", target.password_hash)
    else:
        repo.save.assert_not_awaited()
        assert target.password_hash == original_hash


@pytest.mark.parametrize("password", ["short", "a" * 73, "я" * 37])
def test_invalid_password_rejected(password):
    from pydantic import ValidationError

    from app.user.schema import ChangePasswordRequest

    with pytest.raises(ValidationError):
        ChangePasswordRequest(new_password=password)
