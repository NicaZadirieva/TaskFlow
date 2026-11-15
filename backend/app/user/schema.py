from collections.abc import Iterable
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from app.user.models import User


class TenantRole(Enum):
    OWNER = "OWNER"  # ты (фрилансер)
    CLIENT = "CLIENT"  # заказчик
    TEAM = "TEAM"  # твои помощники (если будут)


# Добавление пользователя в существующий tenant.
class CreateUserRequest(BaseModel):
    login: str
    email: str
    name: str
    password: str
    tenant_id: int
    role: TenantRole
    hourly_rate: int | None = None
    is_active: bool = True


class JWTResponse(BaseModel):
    jwt: str


class UserLoginRequest(BaseModel):
    email: str
    password: str
    model_config = {"extra": "forbid"}


class UserDto(BaseModel):
    id: int
    login: str
    tenant_id: int
    role: TenantRole
    name: str
    email: str
    is_active: bool
    hourly_rate: int | None


class GetUsersResponse(BaseModel):
    users: list[UserDto]


# получение текущего юзера


class GetCurrentUserResponse(BaseModel):
    user_id: int
    role: TenantRole
    tenant_id: int


class UpdateUserRequest(BaseModel):
    name: str
    email: str
    role: TenantRole
    is_active: bool
    hourly_rate: int | None = None


def users_response(users: Iterable["User"]) -> GetUsersResponse:
    """Return only public user fields for an already authorized tenant user list."""
    return GetUsersResponse(
        users=[
            UserDto(
                name=user.name,
                email=user.email,
                id=user.id,
                tenant_id=user.tenant_id,
                role=TenantRole(user.role.value),
                is_active=user.is_active,
                hourly_rate=user.hourly_rate,
                login=user.login,
            )
            for user in users
        ]
    )
