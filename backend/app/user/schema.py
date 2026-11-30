from collections.abc import Iterable
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field, field_validator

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
    qualification_level: int | None = Field(default=None, ge=1, le=5, strict=True)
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
    qualification_level: int | None = None


class GetUsersResponse(BaseModel):
    users: list[UserDto]


# получение текущего юзера


class GetCurrentUserResponse(BaseModel):
    user_id: int
    role: TenantRole
    tenant_id: int
    tenant_slug: str


class UpdateUserRequest(BaseModel):
    name: str
    email: str
    role: TenantRole
    is_active: bool
    qualification_level: int | None = Field(default=None, ge=1, le=5, strict=True)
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
                qualification_level=user.qualification_level,
                login=user.login,
            )
            for user in users
        ]
    )


class ChangePasswordRequest(BaseModel):
    new_password: str = Field(min_length=6)
    model_config = {"extra": "forbid"}

    @field_validator("new_password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        """Reject passwords exceeding bcrypt's 72-byte limit before hashing."""
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes")
        return value
