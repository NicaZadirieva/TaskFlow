from pydantic import BaseModel, Field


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
