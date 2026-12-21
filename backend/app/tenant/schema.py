from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator


class CreateTenantRequest(BaseModel):
    name: str
    slug: str
    admin_email: str
    admin_password: str = Field(min_length=6)
    admin_login: str | None = None
    admin_name: str = "Owner"


class CreateTenantResponse(BaseModel):
    tenant_id: int


class GetTenantResponse(BaseModel):
    slug: str
    name: str
    tenant_id: int


class KnowledgeSettings(BaseModel):
    knowledge_risk_threshold: int = Field(ge=1, le=200, strict=True)
    timezone: str | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("Timezone must be a valid IANA timezone") from exc
        return value
