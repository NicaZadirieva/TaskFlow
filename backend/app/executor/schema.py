from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from app.overtime.schema import WorkSchedule
from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    NaiveDatetime,
    model_validator,
)

if TYPE_CHECKING:
    from app.executor.models import Executor
    from app.user.models import User


# --------- CREATE -----------
class CreateExecutorRequest(BaseModel):
    task_id: int
    login: str
    role_in_task: str = Field(min_length=1, max_length=15)
    version: int | None = None
    hours: Decimal | None = None
    planned: Decimal | None = None
    hourly_rate: int | None = None


class CreateExecutorResponse(BaseModel):
    id: int
    user_id: int
    user_name: str
    role_in_task: str
    is_active: bool
    login: str
    email: str
    version: int
    hours: Decimal | None = None
    planned: Decimal | None = None
    hourly_rate: int | None = None


# --------- UPDATE -----------


class AddHoursToExecutorRequest(BaseModel):
    id: int
    task_id: int
    user_id: int
    today_hours_to_add: Decimal = Field(ge=0)
    comment: str | None = Field(default=None, max_length=5000)
    local_started_at: NaiveDatetime | None = None

    @model_validator(mode="after")
    def validate_local_duration(self) -> "AddHoursToExecutorRequest":
        """Bound dated work entries while retaining legacy duration-only requests."""
        if self.local_started_at is not None and self.today_hours_to_add > 24:
            raise ValueError("A work entry cannot exceed 24 hours")
        return self


class AddHoursToExecutorResponse(BaseModel):
    id: int
    user_id: int
    hourly_rate: int | None = None
    user_hours: Decimal | None = None
    user_planned: Decimal | None = None
    all_hours: Decimal | None = None
    all_planned: Decimal | None = None


class HoursEntryRequest(BaseModel):
    task_id: int


class CorrectHoursEntryRequest(HoursEntryRequest):
    hours: Decimal = Field(ge=0, max_digits=6, decimal_places=2)
    local_started_at: NaiveDatetime | None = None


# -------- Change Assignee Hours ---------
class OwnerChangeAssigneeHoursRequest(BaseModel):
    id: int
    hours: Decimal
    planned: Decimal | None = None
    task_id: int
    user_id: int


class OwnerChangeAssigneeHoursResponse(BaseModel):
    id: int
    user_id: int
    hourly_rate: int | None = None
    user_hours: Decimal | None = None
    user_planned: Decimal | None = None
    all_hours: Decimal | None = None
    all_planned: Decimal | None = None


# -------- Soft Delete User (removed=True) ------------
class RemoveUserFromTaskRequest(BaseModel):
    assignment_id: int | None = None
    task_id: int
    user_id: int
    remove_reason: str | None = None


class RemoveUserFromTaskResponse(BaseModel):
    id: int
    task_id: int
    user_id: int
    user_name: str
    role_in_task: str
    is_active: bool
    login: str
    email: str
    version: int
    hours: Decimal | None = None
    planned: Decimal | None = None
    hourly_rate: int | None = None


# --------- Reassigned User (removed=False) ----------
class ReassignedUserTaskRequest(BaseModel):
    assignment_id: int | None = None
    task_id: int
    user_id: int
    reassigned_reason: str | None = None


class ReassignedUserTaskResponse(BaseModel):
    id: int
    task_id: int
    user_id: int


# ---------- GET -------------


# ----------Получение задач, у которых есть исполнитель (вместе с фильтрами)-------------


class TaskStatus(str, Enum):
    OPEN = "OPEN"
    BACKLOG = "BACKLOG"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TagShortOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    name: str
    description: str | None = None


class TaskShortOut(BaseModel):
    """Краткая инфа о задаче для вложения в ExecutorOut."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    project_id: int | None = None

    title: str
    description: str | None = None

    status: TaskStatus
    priority: TaskPriority

    due_date: datetime | None = None

    estimated_hours: Decimal | None = None
    actual_hours: Decimal | None = None

    created_by: int
    created_at: datetime
    tags: list[TagShortOut] = []


# ----------Получение всех исполнителей --------


class ExecutorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    work_schedule: WorkSchedule | None = None
    effective_work_schedule: WorkSchedule = Field(default_factory=WorkSchedule)

    name: str = Field(validation_alias=AliasChoices("name", AliasPath("user", "name")))
    login: str = Field(
        validation_alias=AliasChoices("login", AliasPath("user", "login"))
    )

    id: int
    tenant_id: int

    user_id: int
    task_id: int

    role_in_task: str
    assigned_at: datetime
    is_active: bool
    removed: bool

    remove_reason: str | None = None
    reassigned_reason: str | None = None
    hours: Decimal | None = None
    planned: Decimal | None = None
    hourly_rate: int | None = None
    task: TaskShortOut


class ExecutorListOut(BaseModel):
    items: list[ExecutorOut]


def create_executor_response(
    executor: "Executor", user: "User"
) -> CreateExecutorResponse:
    """Return assignment details with the assigned user's public identity fields."""
    return CreateExecutorResponse(
        id=executor.id,
        user_id=executor.user_id,
        user_name=user.name,
        role_in_task=executor.role_in_task,
        hours=executor.hours,
        planned=executor.planned,
        hourly_rate=executor.hourly_rate,
        is_active=executor.is_active,
        login=user.login,
        email=user.email,
        version=executor.version,
    )


def removed_executor_response(
    executor: "Executor", user: "User"
) -> RemoveUserFromTaskResponse:
    """Return the removed assignment with the assigned user's public identity fields."""
    return RemoveUserFromTaskResponse(
        id=executor.id,
        user_id=executor.user_id,
        task_id=executor.task_id,
        user_name=user.name,
        role_in_task=executor.role_in_task,
        hours=executor.hours,
        planned=executor.planned,
        is_active=executor.is_active,
        login=user.login,
        email=user.email,
        version=executor.version,
    )
