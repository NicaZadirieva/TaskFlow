import logging

from fastapi import APIRouter, HTTPException

from app.tenant.repository import TenantRepoDeps
from app.user.current_user import CurrentUserDeps
from app.user.schema import (
    ChangePasswordRequest,
    CreateUserRequest,
    GetCurrentUserResponse,
    GetUsersResponse,
    JWTResponse,
    TenantRole,
    TenantSelectionResponse,
    UpdateUserRequest,
    UserLoginRequest,
    users_response,
)
from app.user.service import UserServiceDeps

router = APIRouter(prefix="/v1/user", tags=["User"])
logger = logging.getLogger(__name__)


@router.post(
    "/create",
    response_model=JWTResponse,
    status_code=201,
    summary="Создает юзера",
    description="""Создает юзера""",
)
async def create_user(
    data: CreateUserRequest, current_user: CurrentUserDeps, service: UserServiceDeps
):
    jwt = await service.create(data, current_user)
    return JWTResponse(jwt=jwt)


@router.post(
    "/login",
    response_model=JWTResponse | TenantSelectionResponse,
    status_code=200,
    summary="Авторизовывает пользователя",
    description="""
    Авторизовывает пользователя
    """,
)
async def login(data: UserLoginRequest, service: UserServiceDeps):
    jwt = await service.authenticate(data)
    if jwt is None:
        raise HTTPException(401, "Wrong email or password")
    if isinstance(jwt, TenantSelectionResponse):
        return jwt
    return JWTResponse(jwt=jwt)


@router.get(
    "/users",
    response_model=GetUsersResponse,
    status_code=200,
    summary="Получает пользователей для текущего тенанта",
    description="""
Получает пользователей для текущего тенанта
""",
)
async def get_users(current_user: CurrentUserDeps, service: UserServiceDeps):
    users = await service.get_users_by_tenant_id(current_user.tenant_id)
    if not users:
        raise HTTPException(403, "Tenant not exists")
    return users_response(users)


@router.get("/current", response_model=GetCurrentUserResponse, status_code=200)
async def get_current_user(current_user: CurrentUserDeps, tenant_repo: TenantRepoDeps):
    """Return the authenticated user's identity and tenant slug; reject missing tenants."""
    tenant = await tenant_repo.get_by_id(current_user.tenant_id)
    if tenant is None:
        raise HTTPException(403, "Tenant not exists")
    return GetCurrentUserResponse(
        user_id=current_user.id,
        role=TenantRole[current_user.role.value],
        tenant_id=current_user.tenant_id,
        tenant_slug=tenant.slug,
    )


@router.put("/{user_id}", status_code=204)
async def update_user(
    user_id: int,
    data: UpdateUserRequest,
    current_user: CurrentUserDeps,
    service: UserServiceDeps,
):
    await service.update(user_id, data, current_user)


@router.patch("/{user_id}/password", status_code=204)
async def change_password(
    user_id: int,
    data: ChangePasswordRequest,
    current_user: CurrentUserDeps,
    service: UserServiceDeps,
):
    """Change a tenant user's password as an active OWNER, returning no content."""
    await service.change_password(user_id, data.new_password, current_user)
