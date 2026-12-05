from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import (
    AliasChoices,
    AliasPath,
    BaseModel,
    ConfigDict,
    Field,
    NaiveDatetime,
    model_validator,
)

from app.overtime.schema import WorkSchedule


class TaskActivityKind(str, Enum):
    HOURS_ADDED = "hours_added"
    HOURS_CORRECTED = "hours_corrected"
    ESTIMATION_FAILED = "estimation_failed"

if TYPE_CHECKING:
    from app.executor.models import Executor
    from app.user.models import User


# =============================================================================
# CREATE — назначение исполнителя на задачу
# =============================================================================
#
# Назначение возможно:
#   • OWNER'ом — по логину существующего участника (login);
#   • через приглашение по email — отдельный эндпоинт
#     POST /v1/invitation/task (см. README «Приглашение исполнителя по
#     email»), здесь не описывается.
#
# Ограничения из README:
#   • нельзя назначать CLIENT и неактивных пользователей;
#   • повторное назначение той же (user, role) пары запрещено;
#   • role_in_task должен быть из квалификации специалиста
#     (README «Квалификация по рабочим ролям»), если квалификация задана.
# =============================================================================


class CreateExecutorRequest(BaseModel):
    # id задачи, к которой привязывается назначение.
    task_id: int

    # Логин существующего участника организации (User.login).
    # Используется вместо user_id, чтобы OWNER не знал внутренние id.
    login: str

    # Роль специалиста на задаче (Backend / QA / PM / REVIEWER / …).
    # Длина 1..15, как в БД. Значение — из справочника квалификаций
    # (или «свободная» строка, если у пользователя нет квалификации).
    # Повторное назначение той же пары (task_id, user_id, role_in_task)
    # запрещено.
    role_in_task: str = Field(min_length=1, max_length=15)

    # Оптимистичная блокировка. None — при создании.
    version: int | None = None

    # Фактические часы, уже отработанные на задаче (по этой роли).
    # Decimal — чтобы не терять точность (см. README: денежные поля и
    # часы передаются десятичными строками).
    hours: Decimal | None = None

    # Плановые часы по этой роли. Если не заданы — подставляются из
    # проектной/пользовательской ставки и настроек.
    planned: Decimal | None = None

    # Ставка на момент назначения. Приоритет источников:
    #   1) это поле, если задано явно;
    #   2) проектная ставка для пары (user, role);
    #   3) User.hourly_rate (default).
    # Ставка фиксируется в assignment'е и дальше не пересчитывается
    # «на лету»: при изменении проектной ставки backend обновляет её в
    # активных назначениях соответствующей пары (user, role), а снятые
    # и неактивные назначения сохраняют историческое значение.
    hourly_rate: int | None = None


class CreateExecutorResponse(BaseModel):
    # Внутренний id записи Executor (assignment_id) — то, что потом
    # нужно передавать в remove / reassign / work-schedule при
    # нескольких ролях.
    id: int

    user_id: int

    # Отображаемое имя пользователя (User.name).
    user_name: str

    role_in_task: str

    # Активно ли назначение (не removed и не истекло).
    is_active: bool

    login: str
    email: str

    # Версия для оптимистичной блокировки. Сверяется клиентом при
    # последующих изменениях.
    version: int

    hours: Decimal | None = None
    planned: Decimal | None = None
    hourly_rate: int | None = None


# =============================================================================
# UPDATE — добавление / корректировка часов
# =============================================================================


class AddHoursToExecutorRequest(BaseModel):
    # id Executor, к которому добавляются часы (assignment_id).
    id: int

    task_id: int
    user_id: int

    # Сколько часов добавить (инкремент, не замена). >= 0.
    # Если задан local_started_at — не больше 24 за одну запись
    # (см. validate_local_duration ниже).
    today_hours_to_add: Decimal = Field(ge=0)

    # Комментарий к записи о работе. До 5000 символов.
    comment: str | None = Field(default=None, max_length=5000)

    # Локальное (naive) время начала работы. Если None — запись
    # трактуется как legacy-запись «просто длительность», без привязки
    # к интервалу (влияет на расчёт переработок, см. overtime).
    local_started_at: NaiveDatetime | None = None

    @model_validator(mode="after")
    def validate_local_duration(self) -> "AddHoursToExecutorRequest":
        """Ограничиваем почасовые записи с датой 24 часами.

        Legacy-запросы без local_started_at сохраняют прежнее поведение
        (без верхней границы), чтобы не ломать существующий фронт.
        """
        if self.local_started_at is not None and self.today_hours_to_add > 24:
            raise ValueError("A work entry cannot exceed 24 hours")
        return self


class AddHoursToExecutorResponse(BaseModel):
    # id Executor, к которому применили изменение.
    id: int
    user_id: int

    # Ставка, действующая на момент ответа. Для снятых назначений —
    # историческая (ставка не пересчитывается задним числом).
    hourly_rate: int | None = None

    # Часы/план конкретного исполнителя после изменения.
    user_hours: Decimal | None = None
    user_planned: Decimal | None = None

    # Агрегаты по задаче (сумма по всем ролям всех исполнителей).
    all_hours: Decimal | None = None
    all_planned: Decimal | None = None


class HoursEntryRequest(BaseModel):
    # Базовая схема для операций над конкретной записью часов.
    # Используется как родитель для CorrectHoursEntryRequest.
    task_id: int


class CorrectHoursEntryRequest(HoursEntryRequest):
    # Новое значение часов (полная замена, не инкремент).
    # 0..999999.99, 2 знака после запятой — совпадает с Numeric(6,2)
    # и форматом Decimal в ответах.
    hours: Decimal = Field(ge=0, max_digits=6, decimal_places=2)

    # Локальное время начала работы (naive). Аналогично
    # AddHoursToExecutorRequest.local_started_at.
    local_started_at: NaiveDatetime | None = None


# =============================================================================
# CHANGE ASSIGNEE HOURS (OWNER) — прямое переопределение план/факт
# =============================================================================
#
# В отличие от AddHoursToExecutorRequest (инкремент), здесь OWNER
# выставляет значения полностью. Плановые часы участвуют в сценарии
# «Согласование плановых часов» (README): исполнитель может оспорить
# planned, OWNER принимает или инициирует встречу.


class OwnerChangeAssigneeHoursRequest(BaseModel):
    # id Executor (assignment_id). Обязателен всегда: OWNER может
    # менять часы только конкретной записи, т.к. у специалиста может
    # быть несколько ролей.
    id: int

    # Новое значение фактических часов (полная замена).
    hours: Decimal = Field(ge=0, max_digits=6, decimal_places=2)

    # Новое значение плановых часов (полная замена).
    # None — не менять.
    planned: Decimal | None = Field(default=None, ge=0, max_digits=6, decimal_places=2)

    task_id: int
    user_id: int


class OwnerChangeAssigneeHoursResponse(BaseModel):
    # Симметрично AddHoursToExecutorResponse: возвращаем и частные,
    # и агрегированные значения, чтобы фронт мог обновить и карточку
    # исполнителя, и прогресс/стоимость задачи.
    id: int
    user_id: int
    hourly_rate: int | None = None
    user_hours: Decimal | None = None
    user_planned: Decimal | None = None
    all_hours: Decimal | None = None
    all_planned: Decimal | None = None


# =============================================================================
# SOFT DELETE / REMOVE USER FROM TASK (removed=True)
# =============================================================================
#
# Снятие исполнителя — soft delete: запись Executor остаётся,
# removed=True, часы/ставка сохраняются (вклад в итоги проекта не
# обнуляется). Восстановление — через reassign (см. ниже).
#
# assignment_id обязателен при нескольких ролях; при одной роли
# можно опустить.


class RemoveUserFromTaskRequest(BaseModel):
    # id Executor. Если ролей несколько и assignment_id не задан —
    # backend вернёт 422. При одной роли поле можно опустить.
    assignment_id: int | None = None

    task_id: int
    user_id: int

    # Причина снятия. Пишется в историю назначений (README «Страница
    # задачи и история»).
    remove_reason: str | None = None


class RemoveUserFromTaskResponse(BaseModel):
    # Снимок снятого назначения: is_active=False, removed=True;
    # часы/ставка/роль — исторические (ставка не пересчитывается,
    # часы не обнуляются).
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


# =============================================================================
# REASSIGN USER (removed=False) — возврат исполнителя на задачу
# =============================================================================
#
# Сохраняет историческую ставку и роль снятого назначения: возврат
# не создаёт новую запись, а «расколдовывает» прежнюю. Пары
# (task_id, user_id, role_in_task) должны быть уникальны — повторное
# назначение той же активной пары запрещено.


class ReassignedUserTaskRequest(BaseModel):
    # id Executor, которое возвращаем. При нескольких ролях обязателен
    # (иначе 422).
    assignment_id: int | None = None

    task_id: int
    user_id: int

    # Причина возврата. Пишется в историю назначений.
    reassigned_reason: str | None = None


class ReassignedUserTaskResponse(BaseModel):
    # Минимальный ответ: id восстановленной записи и её связи.
    # Полный набор полей клиент получает отдельным GET.
    id: int
    task_id: int
    user_id: int


# =============================================================================
# GET — чтение исполнителей по задаче
# =============================================================================


class TaskStatus(str, Enum):
    # Значения статусов задачи. Используются в TaskShortOut и в
    # правилах видимости (CLIENT не видит BACKLOG, README п.4/п.7).
    OPEN = "OPEN"
    BACKLOG = "BACKLOG"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"


class TaskPriority(str, Enum):
    # Приоритеты. urgent_tasks в аналитике = high|critical + не DONE.
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TagShortOut(BaseModel):
    # Краткая метка задачи (GithubLabel). M:M Task ↔ GithubLabel.
    # В контракте нужна только как вложенный объект TaskShortOut.
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    name: str
    description: str | None = None


class TaskShortOut(BaseModel):
    # Краткая инфа о задаче, вкладывается в ExecutorOut.
    # Не заменяет полный TaskOut — здесь только то, что нужно для
    # отображения карточки исполнителя.
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    project_id: int | None = None

    title: str
    description: str | None = None

    status: TaskStatus
    priority: TaskPriority

    # Планируемая дата выполнения (datetime | None).
    due_date: datetime | None = None

    # Часы задачи — из Task, не из Executor. Нужны, чтобы фронт мог
    # показать контекст без отдельного запроса.
    estimated_hours: Decimal | None = None
    actual_hours: Decimal | None = None

    created_by: int
    created_at: datetime
    # Теги задачи. Пустой список по умолчанию — не None, чтобы клиент
    # не разбирал два кейса.
    tags: list[TagShortOut] = []


class ExecutorOut(BaseModel):
    # Полное представление назначения для списков и карточки.
    #
    # work_schedule / effective_work_schedule:
    #   • work_schedule         — переопределение расписания на уровне
    #                             назначения (может быть None);
    #   • effective_work_schedule — уже вычисленное итоговое расписание
    #                             (с учётом профиля пользователя и
    #                             переопределения назначения, README
    #                             «Рабочие часы и переработки»).
    #   Используется на фронте для подсветки переработок.
    model_config = ConfigDict(from_attributes=True)
    work_schedule: WorkSchedule | None = None
    effective_work_schedule: WorkSchedule = Field(default_factory=WorkSchedule)

    # name и login берутся из связанного User (через relationship
    # user.name / user.login), но допускают и плоские алиасы
    # ("name"/"login") — чтобы схему можно было отдавать из ORM как
    # есть.
    name: str = Field(validation_alias=AliasChoices("name", AliasPath("user", "name")))
    login: str = Field(
        validation_alias=AliasChoices("login", AliasPath("user", "login"))
    )

    # id Executor (assignment_id, нужен клиенту для remove / reassign /
    # work-schedule).
    id: int

    tenant_id: int

    user_id: int
    task_id: int

    role_in_task: str

    # Дата назначения.
    assigned_at: datetime

    # Активность и soft-delete.
    # Семантика: is_active=False при removed=True; после reassign —
    # снова is_active=True, removed=False.
    is_active: bool
    removed: bool

    # Причины снятия/возврата. Пишутся в историю.
    remove_reason: str | None = None
    reassigned_reason: str | None = None

    # Часы и ставка — по конкретной роли (assignment'у).
    # Для снятых — исторические значения: ставка не пересчитывается,
    # часы не обнуляются.
    hours: Decimal | None = None
    planned: Decimal | None = None
    hourly_rate: int | None = None

    # Вложенная краткая задача.
    task: TaskShortOut


class ExecutorListOut(BaseModel):
    # Обёртка списка — единый формат для пагинируемых ответов.
    items: list[ExecutorOut]


# =============================================================================
# FACTORY-ФУНКЦИИ — сериализация ORM-моделей в DTO
# =============================================================================


def create_executor_response(
    executor: "Executor", user: "User"
) -> CreateExecutorResponse:
    """Собирает CreateExecutorResponse из ORM.

    Разделение executor и user сделано намеренно: часть полей
    (login/email/user_name) живёт в User, а не в Executor.
    """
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
    """Собирает RemoveUserFromTaskResponse из ORM.

    Часы/ставка/роль сохраняются как есть — это исторический снимок
    снятого назначения.
    """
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
