from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.shared import models  # noqa: F401
from app.user.jwt import decode_access_token
from app.user.routes import router
from app.user.security import get_hashed_password
from app.user.service import UserService, get_user_service


@pytest.fixture
def login_api():
    """Expose real credential verification with controlled cross-tenant accounts."""
    password_hash = get_hashed_password("password")
    users = [
        SimpleNamespace(
            id=11, tenant_id=1, is_active=True, password_hash=password_hash
        ),
        SimpleNamespace(
            id=22, tenant_id=2, is_active=True, password_hash=password_hash
        ),
        SimpleNamespace(
            id=33, tenant_id=3, is_active=False, password_hash=password_hash
        ),
        SimpleNamespace(
            id=44,
            tenant_id=4,
            is_active=True,
            password_hash=get_hashed_password("different"),
        ),
    ]
    repo = AsyncMock()
    repo.get_all_by_email.return_value = users
    tenants = AsyncMock()
    tenants.get_by_id.side_effect = lambda tenant_id: SimpleNamespace(
        id=tenant_id, name=f"Tenant {tenant_id}", slug=f"tenant-{tenant_id}"
    )
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_user_service] = lambda: UserService(repo, tenants)
    with TestClient(app) as client:
        yield client, repo


def test_login_requires_choice_without_issuing_token(login_api):
    client, _ = login_api
    response = client.post(
        "/v1/user/login", json={"email": "shared@example.com", "password": "password"}
    )
    assert response.status_code == 200
    assert response.json() == {
        "tenants": [
            {"tenant_id": 1, "name": "Tenant 1", "slug": "tenant-1"},
            {"tenant_id": 2, "name": "Tenant 2", "slug": "tenant-2"},
        ]
    }


@pytest.mark.parametrize("tenant_id,user_id", [(1, 11), (2, 22)])
def test_selected_tenant_determines_token_identity(login_api, tenant_id, user_id):
    client, _ = login_api
    response = client.post(
        "/v1/user/login",
        json={
            "email": "shared@example.com",
            "password": "password",
            "tenant_id": tenant_id,
        },
    )
    assert response.status_code == 200
    assert decode_access_token(response.json()["jwt"]) == user_id


@pytest.mark.parametrize("tenant_id", [3, 4, 999])
def test_selection_cannot_bypass_password_or_active_status(login_api, tenant_id):
    client, _ = login_api
    response = client.post(
        "/v1/user/login",
        json={
            "email": "shared@example.com",
            "password": "password",
            "tenant_id": tenant_id,
        },
    )
    assert response.status_code == 401


def test_single_matching_account_logs_in_directly(login_api):
    client, _ = login_api
    response = client.post(
        "/v1/user/login", json={"email": "shared@example.com", "password": "different"}
    )
    assert response.status_code == 200
    assert decode_access_token(response.json()["jwt"]) == 44


def test_unknown_email_and_wrong_password_return_same_error(login_api):
    client, repo = login_api
    wrong = client.post(
        "/v1/user/login", json={"email": "shared@example.com", "password": "wrong"}
    )
    repo.get_all_by_email.return_value = []
    missing = client.post(
        "/v1/user/login", json={"email": "missing@example.com", "password": "wrong"}
    )
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()
