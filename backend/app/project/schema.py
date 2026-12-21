from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.task.models import Status


class ProjectTaskOut(BaseModel):
    preliminary_estimate: Decimal = Decimal(0)
    missing_knowledge_count: int = 0
    knowledge_high_risk: bool = False

    id: int
    title: str
    status: Status


class ProjectClientIn(BaseModel):
    user_id: int = Field(gt=0)
    importance: Literal["primary", "secondary"]
    job_title: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] | None
    ) = None
    contact_topics: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None
    ) = None
    phone: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None
    ) = None
    contact_time: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=250)] | None
    ) = None


class ProjectClientOut(ProjectClientIn):
    name: str


class ProjectClientsRequest(BaseModel):
    clients: list[ProjectClientIn] = Field(default_factory=list)

    @field_validator("clients")
    @classmethod
    def unique_clients(cls, value: list[ProjectClientIn]) -> list[ProjectClientIn]:
        """Reject assigning the same client more than once."""
        if len({entry.user_id for entry in value}) != len(value):
            raise ValueError("Each client must be unique")
        return value


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str | None = None
    budget_hours: Decimal | None
    budget: Decimal | None
    deadline: datetime | None
    tasks: list[ProjectTaskOut]
    progress: int
    clients: list[ProjectClientOut] = Field(default_factory=list)
    preliminary_estimate: Decimal


class CreateProjectRequest(ProjectClientsRequest):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    budget_hours: Decimal | None = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )
    budget: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    deadline: datetime | None = None
    client_id: int | None = Field(default=None, gt=0)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name must not be blank")
        return value

    @field_validator("deadline")
    @classmethod
    def naive_deadline(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.utcoffset() is not None:
            raise ValueError("Deadline must not include a timezone")
        return value


class CreateProjectResponse(BaseModel):
    id: int


class UpdateProjectBudgetRequest(BaseModel):
    budget: Decimal | None = Field(ge=0, max_digits=10, decimal_places=2)
    budget_hours: Decimal | None = Field(ge=0, max_digits=10, decimal_places=2)


class ProjectRateIn(BaseModel):
    user_id: int = Field(gt=0)
    role: str = Field(min_length=1, max_length=15)
    hourly_rate: int = Field(ge=0)

    @field_validator("role")
    @classmethod
    def strip_role(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Role must not be blank")
        return value


class ProjectRateOut(ProjectRateIn):
    id: int
    model_config = {"from_attributes": True}


class ProjectExecutorIn(BaseModel):
    user_id: int = Field(gt=0)


class ProjectExecutorOut(BaseModel):
    id: int
    user_id: int
    user_name: str


class ProjectExecutorListOut(BaseModel):
    executors: list[ProjectExecutorOut]


class ProjectQualificationCoefficient(BaseModel):
    role: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=15)
    ]
    level: int = Field(ge=1, le=5, strict=True)
    coefficient: Decimal = Field(ge=0, le=1, decimal_places=3)


class ProjectQualificationSettings(BaseModel):
    mode: Literal["standard", "coefficients"] = "standard"
    coefficients: list[ProjectQualificationCoefficient] = Field(default_factory=list)

    @field_validator("coefficients")
    @classmethod
    def validate_unique_coefficients(
        cls, coefficients: list[ProjectQualificationCoefficient]
    ) -> list[ProjectQualificationCoefficient]:
        """Reject ambiguous weights for the same role and level."""
        if len({(entry.role, entry.level) for entry in coefficients}) != len(
            coefficients
        ):
            raise ValueError("Each role and qualification level must be unique")
        return coefficients
