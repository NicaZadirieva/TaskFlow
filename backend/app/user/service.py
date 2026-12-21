from typing import Annotated

from fastapi import Depends, HTTPException

from app.overtime.repository import replace_work_hours
from app.tenant.repository import TenantRepoDeps, TenantRepository
from app.user.jwt import create_access_token
from app.user.models import TenantRole, User, UserRoleRate
from app.user.schema import (
    CreateUserRequest,
    JWTResponse,
    LoginTenant,
    TenantSelectionResponse,
    UpdateUserRequest,
    UserLoginRequest,
)
from app.user.security import get_hashed_password, verify_password

from .repository import UserRepoDeps, UserRepository


class UserService:
    def __init__(self, user_repo: UserRepository, tenant_repo: TenantRepository):
        self.user_repo = user_repo
        self.tenant_repo = tenant_repo

    async def create(self, data: CreateUserRequest, current_user: User):
        if not current_user.is_active or current_user.role != TenantRole.OWNER:
            raise HTTPException(403, "User not allowed to create users")
        if data.tenant_id != current_user.tenant_id:
            raise HTTPException(403, "User not allowed to create users in this tenant")
        user = await self.user_repo.get_by_email(data.email, current_user.tenant_id)
        if user:
            raise HTTPException(400, "User already exists")
        new_user = User(
            login=data.login,
            name=data.name,
            email=data.email,
            password_hash=get_hashed_password(data.password),
            tenant_id=current_user.tenant_id,
            hourly_rate=data.hourly_rate,
            rate_calculation_type=data.rate_calculation_type,
            rate_threshold_hours=data.rate_threshold_hours,
            rate_k1=data.rate_k1,
            rate_k2=data.rate_k2,
            work_schedule=data.work_schedule.model_dump(mode="json")
            if data.work_schedule
            else None,
            qualifications=(
                []
                if data.role.value == "CLIENT"
                else [entry.model_dump() for entry in data.qualifications]
            ),
            is_active=data.is_active,
            role=TenantRole[data.role.value],
        )
        new_user.role_rates = self._role_rates_for_create(data)
        if data.work_schedule is not None:
            self.user_repo.db_session.add(new_user)
            await self.user_repo.db_session.flush()
            try:
                await replace_work_hours(
                    self.user_repo.db_session, new_user.id, data.work_schedule
                )
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
        saved_user = await self.user_repo.save(new_user)
        return create_access_token(saved_user.id)

    async def update(self, user_id: int, data: UpdateUserRequest, current_user: User):
        if not current_user.is_active or current_user.role != TenantRole.OWNER:
            raise HTTPException(403, "User not allowed to update users")
        user = await self.user_repo.get_by_id(user_id)
        if user is None or user.tenant_id != current_user.tenant_id:
            raise HTTPException(404, "User not found")
        existing = await self.user_repo.get_by_email(data.email, current_user.tenant_id)
        if existing is not None and existing.id != user.id:
            raise HTTPException(400, "User already exists")
        user.name = data.name
        user.email = data.email
        user.role = TenantRole[data.role.value]
        user.is_active = data.is_active
        if data.role.value == "CLIENT":
            user.hourly_rate = None
        elif "hourly_rate" in data.model_fields_set:
            user.hourly_rate = data.hourly_rate
        if "rate_calculation_type" in data.model_fields_set:
            user.rate_calculation_type = data.rate_calculation_type
        if "rate_threshold_hours" in data.model_fields_set:
            user.rate_threshold_hours = data.rate_threshold_hours
        if "rate_k1" in data.model_fields_set:
            user.rate_k1 = data.rate_k1
        if "rate_k2" in data.model_fields_set:
            user.rate_k2 = data.rate_k2
        await self._update_work_schedule(user, data)
        self._update_qualifications(user, data)
        self._update_role_rates(user, data)
        await self.user_repo.save(user)

    @staticmethod
    def _role_rates_for_create(data: CreateUserRequest) -> list[UserRoleRate]:
        if data.role.value == "CLIENT":
            return []
        if data.role_rates is not None:
            return [
                UserRoleRate(role=value.role, hourly_rate=value.hourly_rate)
                for value in data.role_rates
            ]
        if data.hourly_rate is None:
            return []
        return [
            UserRoleRate(role=value.role, hourly_rate=data.hourly_rate)
            for value in data.qualifications
        ]

    def _update_role_rates(self, user: User, data: UpdateUserRequest) -> None:
        if user.role == TenantRole.CLIENT:
            user.role_rates = []
            return
        if "role_rates" not in data.model_fields_set:
            return
        user.role_rates = [
            UserRoleRate(role=value.role, hourly_rate=value.hourly_rate)
            for value in data.role_rates or []
        ]

    async def _update_work_schedule(self, user: User, data: UpdateUserRequest) -> None:
        if "work_schedule" not in data.model_fields_set:
            return
        try:
            await replace_work_hours(
                self.user_repo.db_session, user.id, data.work_schedule
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        user.work_schedule = (
            data.work_schedule.model_dump(mode="json") if data.work_schedule else None
        )

    def _update_qualifications(self, user: User, data: UpdateUserRequest) -> None:
        if user.role == TenantRole.CLIENT:
            return self._clear_qualifications(user)
        if "qualifications" not in data.model_fields_set:
            return
        self._set_qualifications(user, data)

    @staticmethod
    def _clear_qualifications(user: User) -> None:
        user.qualifications = []
        user.qualification_level = None

    @staticmethod
    def _set_qualifications(user: User, data: UpdateUserRequest) -> None:
        user.qualifications = [entry.model_dump() for entry in data.qualifications]
        user.qualification_level = None

    async def change_password(
        self, user_id: int, new_password: str, current_user: User
    ):
        """Save a password hash; reject inactive/non-owner actors and foreign users."""
        if not current_user.is_active or current_user.role != TenantRole.OWNER:
            raise HTTPException(403, "User not allowed to change passwords")
        user = await self.user_repo.get_by_id(user_id)
        if user is None or user.tenant_id != current_user.tenant_id:
            raise HTTPException(404, "User not found")
        user.password_hash = get_hashed_password(new_password)
        await self.user_repo.save(user)

    async def get_user(self, user_id: int):
        return await self.user_repo.get_by_id(user_id)

    async def authenticate(
        self, data: UserLoginRequest
    ) -> JWTResponse | TenantSelectionResponse:
        """Verify credentials or return matching tenant choices; raise 401 on failure."""
        candidates = await self.user_repo.get_all_by_email(data.email)
        users = [
            user
            for user in candidates
            if user.is_active
            and (data.tenant_id is None or user.tenant_id == data.tenant_id)
            and verify_password(data.password, user.password_hash)
        ]
        if not users:
            raise HTTPException(401, "Wrong email or password")
        if len(users) == 1:
            return JWTResponse(jwt=create_access_token(users[0].id))
        tenants = []
        for user in users:
            tenant = await self.tenant_repo.get_by_id(user.tenant_id)
            if tenant is not None:
                tenants.append(
                    LoginTenant(tenant_id=tenant.id, name=tenant.name, slug=tenant.slug)
                )
        return TenantSelectionResponse(tenants=tenants)

    async def get_users_by_tenant_id(self, tenant_id: int):
        tenant = await self.tenant_repo.get_by_id_with_users(tenant_id)
        if tenant is None:
            return None
        return tenant.users


def get_user_service(user_repo: UserRepoDeps, tenant_repo: TenantRepoDeps):
    return UserService(user_repo, tenant_repo)


UserServiceDeps = Annotated[UserService, Depends(get_user_service)]
