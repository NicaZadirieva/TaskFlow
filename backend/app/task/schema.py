from datetime import UTC, datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any, Literal

from fastapi import Depends, Query
from pydantic import (
    AliasPath,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    computed_field,
)

from app.overtime.schema import OvertimeStatistics, ProjectOvertimeRule, WorkSchedule
from app.task.models import Priority, Status


class TaskDeadlineWarning(BaseModel):
    kind: Literal["project_deadline", "planned_hours"] = "project_deadline"
    task_id: int
    title: str
    due_date: datetime
    project_id: int | None = None
    project_name: str | None = None
    project_deadline: datetime | None = None
    planned_hours: Decimal | None = None
    remaining_hours: Decimal | None = None
    available_hours: Decimal | None = None
    expected_finish: datetime | None = None
    timezone: str = "Europe/Moscow"


class UpdateTaskStatusRequest(BaseModel):
    version: int = Field(gt=0)
    status: Status


class AdminGetAllTasksResponse(BaseModel):
    project_id: int | None = None

    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None

    status: Status = Status.BACKLOG
    priority: Priority = Priority.MEDIUM

    due_date: datetime | None = None

    estimated_budget: Decimal | None = Field(
        default=None,
        max_digits=12,
        decimal_places=2,
        ge=0,
    )
    actual_budget: Decimal | None = Field(
        default=None,
        max_digits=12,
        decimal_places=2,
        ge=0,
    )

    estimated_hours: Decimal | None = Field(
        default=None,
        max_digits=5,
        decimal_places=2,
        ge=0,
    )
    actual_hours: Decimal | None = Field(
        default=None,
        max_digits=5,
        decimal_places=2,
        ge=0,
    )

    note: dict[str, Any] | None = None
    task_images: list[str] | None = None


class TaskStatisticsOut(BaseModel):
    overtime: OvertimeStatistics | None = None
    overtime_rule: ProjectOvertimeRule | None = None
    urgent_task_ids: list[int]
    overdue_task_ids: list[int]
    urgent_tasks: int
    overdue_tasks: int
    estimated_budget: Decimal
    actual_budget: Decimal
    estimated_hours: Decimal
    actual_hours: Decimal


class TagOut(BaseModel):
    name: str


class UpdateTaskProjectRequest(BaseModel):
    project_id: int | None = Field(gt=0)


class CreateTaskExecutor(BaseModel):
    user_id: int
    login: str
    role_in_task: str = Field(min_length=1, max_length=15)
    is_active: bool
    hours: Decimal
    planned: Decimal
    hourly_rate: int | None = None


class CreateTaskRequest(BaseModel):
    project_id: int | None = None

    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None

    status: Status = Status.BACKLOG
    priority: Priority = Priority.MEDIUM

    due_date: datetime | None = None

    estimated_budget: Decimal | None = Field(
        default=None,
        max_digits=12,
        decimal_places=2,
        ge=0,
    )
    actual_budget: Decimal | None = Field(
        default=None,
        max_digits=12,
        decimal_places=2,
        ge=0,
    )

    estimated_hours: Decimal | None = Field(
        default=None,
        max_digits=5,
        decimal_places=2,
        ge=0,
    )
    actual_hours: Decimal | None = Field(
        default=None,
        max_digits=5,
        decimal_places=2,
        ge=0,
    )

    note: dict[str, Any] | None = None
    task_images: list[str] | None = None
    tags: list[TagOut] | None = None
    executors: list[CreateTaskExecutor] | None = None


class CreateTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int


class EstimateDraftExecutor(BaseModel):
    user_id: int = Field(gt=0)
    role_in_task: str = Field(min_length=1, max_length=15)
    planned: Decimal = Field(ge=0, max_digits=6, decimal_places=2)


class EstimateRoleRequirement(BaseModel):
    role: str = Field(min_length=1, max_length=15)
    count: int = Field(gt=0, strict=True)


class EstimateQualification(BaseModel):
    minimum_level: int | None = Field(default=None, ge=1, le=5, strict=True)
    preferred_level: int = Field(default=5, ge=1, le=5, strict=True)


class FitEstimateOptions(BaseModel):
    qualification_enabled: bool


class EstimateQualificationOut(BaseModel):
    level: int | None
    score: Decimal
    risk: Literal["low", "high", "unknown"]


class FitEstimateRequest(BaseModel):
    qualification: EstimateQualification | None = None
    project_id: int | None = Field(default=None, gt=0)
    task_id: int | None = Field(default=None, gt=0)
    version: int | None = Field(default=None, ge=1)
    estimated_hours: Decimal = Field(ge=0, max_digits=5, decimal_places=2)
    estimated_budget: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    draft_executors: list[EstimateDraftExecutor] = Field(default_factory=list)
    role_requirements: list[EstimateRoleRequirement] = Field(default_factory=list)


class EstimateExecutorOut(CreateTaskExecutor):
    qualification: EstimateQualificationOut | None = None
    hourly_rate: int
    name: str
    email: str


class FitEstimateResponse(BaseModel):
    additions: list[EstimateExecutorOut]
    planned_hours: Decimal
    planned_budget: Decimal
    hours_delta: Decimal
    budget_delta: Decimal
    exact: bool


class UpdateTaskRequest(BaseModel):
    version: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    description: str | None
    status: Status
    priority: Priority
    due_date: datetime | None
    estimated_budget: Decimal | None = Field(ge=0, max_digits=12, decimal_places=2)
    actual_budget: Decimal | None = Field(ge=0, max_digits=12, decimal_places=2)
    estimated_hours: Decimal | None = Field(ge=0, max_digits=5, decimal_places=2)
    actual_hours: Decimal | None = Field(ge=0, max_digits=5, decimal_places=2)
    note: dict[str, Any] | None
    task_images: list[str] | None
    tags: list[TagOut]
    new_executors: list[CreateTaskExecutor] = Field(default_factory=list)


class TaskDeadline(str, Enum):
    # Просрочено
    overdue = "overdue"
    # Остался 1 день
    today = "today"
    # Через 2–4 дня
    this_week = "this_week"
    # Более чем через неделю
    next_week = "next_week"
    # Сдано
    done = "done"


class TaskSortBy(str, Enum):
    created_at = "created_at"
    due_date = "due_date"
    priority = "priority"


class SortOrder(str, Enum):
    asc = "asc"
    desc = "desc"


class TaskFilters(BaseModel):
    ids: list[int] | None = None
    q: str = ""
    limit: int = 100
    offset: int = 0
    sort_by: TaskSortBy = TaskSortBy.created_at
    sort_order: SortOrder = SortOrder.desc

    tag_ids: list[int] | None = None
    priority: list[Priority] | None = None
    status: list[Status] | None = None
    deadline: list[TaskDeadline] | None = None


class TagShortOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    name: str
    description: str | None = None


class ExecutorShortOut(BaseModel):
    """Краткая инфа об исполнителе задачи."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    work_schedule: WorkSchedule | None = None
    effective_work_schedule: WorkSchedule = Field(default_factory=WorkSchedule)
    task_id: int
    user_id: int

    # name/login — через связанного User
    name: str = Field(validation_alias=AliasPath("user", "name"))
    login: str = Field(validation_alias=AliasPath("user", "login"))
    email: str = Field(validation_alias=AliasPath("user", "email"))

    role_in_task: str
    is_active: bool
    removed: bool

    hours: float | None = None
    planned: float | None = None

    hourly_rate: int | None = None
    remove_reason: str | None = None
    reassigned_reason: str | None = None


class TaskOut(BaseModel):
    missing_knowledge_count: int = 0
    knowledge_high_risk: bool = False

    estimation_failed: bool | None = Field(
        default=False, exclude_if=lambda value: value is None
    )
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    version: int
    project_id: int | None = None

    title: str
    description: str | None = None

    status: Status
    priority: Priority

    due_date: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None
    created_by: int

    estimated_budget: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    actual_budget: Decimal | None = Field(default=None, max_digits=12, decimal_places=2)
    estimated_hours: Decimal | None = Field(
        default=None, max_digits=7, decimal_places=2
    )
    actual_hours: Decimal | None = Field(default=None, max_digits=7, decimal_places=2)

    # === новые поля, считаются из исполнителей ===
    executors_estimated_budget: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    executors_actual_budget: Decimal | None = Field(
        default=None, max_digits=12, decimal_places=2
    )
    executors_estimated_hours: Decimal | None = Field(
        default=None, max_digits=7, decimal_places=2
    )
    executors_actual_hours: Decimal | None = Field(
        default=None, max_digits=7, decimal_places=2
    )

    note: dict[str, Any] | None = None
    task_images: list[str] | None = None

    tags: list[TagShortOut] = []
    executors: list[ExecutorShortOut] = Field(default_factory=list)

    @computed_field
    @property
    def overdue_days(self) -> int:
        """Сколько дней задача просрочена. 0 — если не просрочена или закрыта."""
        if self.due_date is None or self.status == Status.DONE:
            return 0

        # due_date из БД — обычно naive UTC, приводим к aware
        due = self.due_date
        if due.tzinfo is None:
            due = due.replace(tzinfo=UTC)

        now = datetime.now(UTC)
        if due >= now:
            return 0
        return (now - due).days


class UserShortOut(BaseModel):
    user_id: int
    login: str
    email: str
    name: str


class TasksOut(BaseModel):
    items: list[TaskOut]
    total: int
    limit: int
    offset: int

    # === новые поля: суммы по странице, посчитаны из исполнителей ===
    total_planned: Decimal = Field(default=Decimal(0), max_digits=12, decimal_places=2)
    total_hours: Decimal = Field(default=Decimal(0), max_digits=12, decimal_places=2)


def _split_csv(v: Any) -> Any:
    """Принимает None, строку 'a,b,c' или список ['a,b,c'] -> список строк."""
    if v is None:
        return None
    items = v if isinstance(v, list) else [v]
    result: list[Any] = []
    for item in items:
        if isinstance(item, str) and "," in item:
            result.extend(s.strip() for s in item.split(",") if s.strip())
        else:
            result.append(item)
    return result or None


CsvIntList = Annotated[list[int], BeforeValidator(_split_csv)]


CsvPriority = Annotated[list[Priority], BeforeValidator(_split_csv)]


CsvStatus = Annotated[list[Status], BeforeValidator(_split_csv)]


CsvDeadline = Annotated[list[TaskDeadline], BeforeValidator(_split_csv)]


async def get_task_filters(
    q: Annotated[str, Query(description="Поиск по названию и описанию")] = "",
    limit: Annotated[
        int,
        Query(ge=1, le=500, description="Лимит записей"),
    ] = 100,
    offset: Annotated[
        int,
        Query(ge=0, description="Смещение"),
    ] = 0,
    sort_by: Annotated[
        TaskSortBy,
        Query(description="Поле сортировки"),
    ] = TaskSortBy.created_at,
    sort_order: Annotated[
        SortOrder,
        Query(description="Порядок сортировки"),
    ] = SortOrder.desc,
    # --- OR-фильтры ---
    ids: Annotated[CsvIntList | None, Query(explode=False)] = None,
    tag_ids: Annotated[CsvIntList | None, Query(explode=False)] = None,
    priority: Annotated[CsvPriority | None, Query(explode=False)] = None,
    status: Annotated[CsvStatus | None, Query(explode=False)] = None,
    deadline: Annotated[CsvDeadline | None, Query(explode=False)] = None,
) -> TaskFilters:
    return TaskFilters(
        ids=ids,
        q=q.strip(),
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        sort_order=sort_order,
        tag_ids=tag_ids,
        priority=priority,
        status=status,
        deadline=deadline,
    )


TaskFiltersDeps = Annotated[TaskFilters, Depends(get_task_filters)]


class TaskCommentRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class TaskActivityOut(BaseModel):
    id: int
    actor_id: int
    actor_name: str
    kind: str
    details: dict[str, Any]
    created_at: datetime
    can_allow_hours_edit: bool = False
    can_edit_hours: bool = False
