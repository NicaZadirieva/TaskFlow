from collections.abc import Iterable
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Annotated

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.overtime.schema import WorkSchedule

if TYPE_CHECKING:
    from app.user.models import User


class TenantRole(Enum):
    OWNER = "OWNER"  # ты (фрилансер)
    CLIENT = "CLIENT"  # заказчик
    TEAM = "TEAM"  # твои помощники (если будут)


class RoleQualification(BaseModel):
    role: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=15)
    ]
    level: int = Field(ge=1, le=5, strict=True)
    model_config = {"extra": "forbid"}


class RoleRate(BaseModel):
    role: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=15)
    ]
    hourly_rate: int = Field(ge=0)


def _validate_rate_policy(
    rate_calculation_type: str,
    rate_threshold_hours: Decimal,
    rate_k1: Decimal,
    rate_k2: Decimal,
) -> None:
    if rate_calculation_type not in {"ordinary", "extended"}:
        raise ValueError("rate_calculation_type must be ordinary or extended")
    if rate_threshold_hours < 0 or rate_k1 <= 0 or rate_k2 <= 0:
        raise ValueError("Rate threshold must be nonnegative and coefficients positive")
class UserQualificationsRequest(BaseModel):
    work_schedule: WorkSchedule | None = None
    qualifications: list[RoleQualification] = Field(default_factory=list)
    role_rates: list[RoleRate] | None = None
    rate_calculation_type: str = "ordinary"
    rate_threshold_hours: Decimal = Field(default=Decimal(0), ge=0, max_digits=8, decimal_places=2)
    rate_k1: Decimal = Field(default=Decimal(1), gt=0, max_digits=8, decimal_places=4)
    rate_k2: Decimal = Field(default=Decimal(1), gt=0, max_digits=8, decimal_places=4)
    # A legacy scalar cannot identify a working role.
    qualification_level: None = None

    @field_validator("qualifications")
    @classmethod
    def unique_roles(cls, values: list[RoleQualification]) -> list[RoleQualification]:
        """Reject multiple levels for the same working role."""
        if len({value.role for value in values}) != len(values):
            raise ValueError("Each working role must be unique")
        return values

    @field_validator("role_rates")
    @classmethod
    def unique_rate_roles(cls, values: list[RoleRate] | None) -> list[RoleRate] | None:
        if values is not None and len({value.role for value in values}) != len(values):
            raise ValueError("Each role rate must be unique")
        return values

    @model_validator(mode="after")
    def validate_rate_policy(self):
        _validate_rate_policy(
            self.rate_calculation_type,
            self.rate_threshold_hours,
            self.rate_k1,
            self.rate_k2,
        )
        return self


# Добавление пользователя в существующий tenant.
class CreateUserRequest(UserQualificationsRequest):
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
    tenant_id: int | None = None
    model_config = {"extra": "forbid"}


class LoginTenant(BaseModel):
    tenant_id: int
    name: str
    slug: str


class TenantSelectionResponse(BaseModel):
    tenants: list[LoginTenant]


class UserDto(BaseModel):
    work_schedule: WorkSchedule = Field(default_factory=WorkSchedule)
    id: int
    login: str
    tenant_id: int
    role: TenantRole
    name: str
    email: str
    is_active: bool
    hourly_rate: int | None
    qualifications: list[RoleQualification] = Field(default_factory=list)
    role_rates: list[RoleRate] = Field(default_factory=list)
    rate_calculation_type: str = "ordinary"
    rate_threshold_hours: Decimal = Decimal(0)
    rate_k1: Decimal = Decimal(1)
    rate_k2: Decimal = Decimal(1)


class GetUsersResponse(BaseModel):
    users: list[UserDto]


# получение текущего юзера


class GetCurrentUserResponse(BaseModel):
    user_id: int
    role: TenantRole
    tenant_id: int
    tenant_slug: str


class UpdateUserRequest(UserQualificationsRequest):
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
                role_rates=[
                    RoleRate(role=row.role, hourly_rate=row.hourly_rate)
                    for row in user.role_rates
                ],
                rate_calculation_type=user.rate_calculation_type,
                rate_threshold_hours=user.rate_threshold_hours,
                rate_k1=user.rate_k1,
                rate_k2=user.rate_k2,
                qualifications=(
                    [] if user.role.value == "CLIENT" else user.qualifications
                ),
                work_schedule=getattr(user, "work_schedule", None) or WorkSchedule(),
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
