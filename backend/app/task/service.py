import csv
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal
from io import BytesIO, StringIO
from itertools import combinations
from typing import Annotated
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, ZipFile

from app.executor.models import Executor
from app.executor.repository import QualificationRepoDeps
from app.github_label.models import GithubLabel
from app.github_label.repository import GithubLabelRepoDeps
from app.project.models import ProjectRate
from app.project.repository import ProjectRepositoryDeps
from app.project.schema import ProjectQualificationSettings
from app.shared.settings import settings
from app.task.access import (
    require_assignees_in_tenant,
    require_project_in_tenant,
    require_qualified_roles,
)
from app.task.deadline_warnings import planned_hours_warning
from app.task.models import Task, TaskActivity
from app.task.schema import (
    CreateTaskExecutor,
    CreateTaskRequest,
    EstimateExecutorOut,
    EstimateQualification,
    EstimateQualificationOut,
    EstimateRoleRequirement,
    FitEstimateRequest,
    FitEstimateResponse,
    TaskDeadlineWarning,
    TaskFilters,
    TaskOut,
    TasksOut,
    TaskStatisticsOut,
    UpdateTaskRequest,
    UpdateTaskStatusRequest,
    UserShortOut,
)
from app.user.models import TenantRole, User
from fastapi import Depends, HTTPException

from .repository import TaskRepoDeps


def _csv_text(value: str) -> str:
    # CSV quoting does not stop spreadsheet applications from evaluating formulas.
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + value
    return value


def _xml_text(value: str) -> str:
    return "".join(
        character
        for character in value
        if ord(character) in (9, 10, 13)
        or 32 <= ord(character) <= 0xD7FF
        or 0xE000 <= ord(character) <= 0xFFFD
        or 0x10000 <= ord(character) <= 0x10FFFF
    )


def _export_due_date(value: datetime | None, format: str) -> str:
    if value is None:
        return ""
    if format != "excel":
        return value.isoformat()
    # Database timestamps without an offset represent UTC throughout the backend.
    aware_value = value.replace(tzinfo=UTC) if value.tzinfo is None else value
    return aware_value.astimezone(timezone(timedelta(hours=3))).strftime(
        "%d.%m.%Y %H:%M МСК"
    )


def _xlsx_sheet(
    rows: list[list[str]], *, task_filters: bool = False, date_column: int | None = None
) -> bytes:
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = Element("worksheet", xmlns=namespace)
    data = SubElement(sheet, "sheetData")
    for row_index, values in enumerate(rows):
        row = SubElement(data, "row")
        for column_index, value in enumerate(values):
            if row_index > 0 and column_index == date_column and value:
                cell = SubElement(row, "c", s="1")
                SubElement(cell, "v").text = value
                continue
            # Explicit strings keep task content literal, including formula prefixes.
            cell = SubElement(row, "c", t="inlineStr", s="0")
            text = SubElement(SubElement(cell, "is"), "t", {"xml:space": "preserve"})
            text.text = _xml_text(value)
    if task_filters and rows:
        SubElement(sheet, "autoFilter", ref=f"A1:{chr(64 + len(rows[0]))}{len(rows)}")
    return tostring(sheet, encoding="utf-8", xml_declaration=True)


def _xlsx_workbook(
    rows: list[list[str]],
    filter_rows: list[list[str]],
    *,
    date_column: int | None = None,
) -> bytes:
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>""",
        )
        archive.writestr(
            "_rels/.rels",
            """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>""",
        )
        archive.writestr(
            "xl/workbook.xml",
            f'''<workbook xmlns="{namespace}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Задачи" sheetId="1" r:id="rId1"/><sheet name="Фильтры" sheetId="2" r:id="rId2"/></sheets></workbook>''',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>""",
        )
        archive.writestr(
            "xl/styles.xml",
            f'''<styleSheet xmlns="{namespace}"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf><xf numFmtId="22" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            _xlsx_sheet(rows, task_filters=True, date_column=date_column),
        )
        archive.writestr("xl/worksheets/sheet2.xml", _xlsx_sheet(filter_rows))
    return output.getvalue()


def _planned_budget(assignments: Iterable[Executor | CreateTaskExecutor]) -> Decimal:
    return sum(
        (
            (item.planned or Decimal(0)) * (item.hourly_rate or 0)
            for item in assignments
        ),
        Decimal(0),
    )


def _pair_allocations(
    first: EstimateExecutorOut,
    second: EstimateExecutorOut,
    hours: Decimal,
    budget: Decimal,
) -> list[list[EstimateExecutorOut]]:
    if first.user_id == second.user_id or first.hourly_rate == second.hourly_rate:
        return []
    split = (budget - hours * second.hourly_rate) / (
        first.hourly_rate - second.hourly_rate
    )
    # Check both adjacent hundredths to expose rounding gaps rather than silently
    # modifying a submitted estimate to make the totals appear to match.
    lower = split.quantize(Decimal("0.01"), rounding=ROUND_FLOOR)
    choices = []
    for first_hours in (lower, lower + Decimal("0.01")):
        if 0 < first_hours < hours:
            choices.append(
                [
                    first.model_copy(update={"planned": first_hours}),
                    second.model_copy(update={"planned": hours - first_hours}),
                ]
            )
    return choices


def _qualified_estimates(
    estimates: list[EstimateExecutorOut],
    level: int | None,
    policy: EstimateQualification,
    coefficients: dict[tuple[str, int | None], Decimal],
) -> list[EstimateExecutorOut]:
    if policy.minimum_level is not None and (
        level is None or level < policy.minimum_level
    ):
        return []
    risk = "unknown"
    if level is not None:
        risk = "low" if level >= policy.preferred_level else "high"
    default_score = min(Decimal(level or 0) / policy.preferred_level, Decimal(1))
    for estimate in estimates:
        estimate.qualification = EstimateQualificationOut(
            level=level,
            score=coefficients.get((estimate.role_in_task, level), default_score),
            risk=risk,
        )
    return estimates


def _qualification_score(choice: list[EstimateExecutorOut]) -> Decimal:
    # Normalize across people so adding a person cannot improve the score alone.
    scores = [item.qualification.score for item in choice if item.qualification]
    return -sum(scores, Decimal(0)) / len(scores) if scores else Decimal(0)


def _best_additions(
    candidates: list[EstimateExecutorOut], hours: Decimal, budget: Decimal
) -> list[EstimateExecutorOut]:
    if hours <= 0 or not candidates:
        return []

    def score(choice: list[EstimateExecutorOut]) -> tuple:
        return (
            abs(_planned_budget(choice) - budget),
            _qualification_score(choice),
            len(choice),
            tuple((item.user_id, item.role_in_task) for item in choice),
        )

    best = min(
        ([candidate.model_copy(update={"planned": hours})] for candidate in candidates),
        key=score,
    )
    for first, second in combinations(candidates, 2):
        best = min([best, *_pair_allocations(first, second, hours, budget)], key=score)
    return best


def _required_additions(
    candidates: list[EstimateExecutorOut],
    requirements: list[EstimateRoleRequirement],
    hours: Decimal,
    budget: Decimal,
) -> list[EstimateExecutorOut]:
    counts: dict[str, int] = {}
    for requirement in requirements:
        counts[requirement.role] = counts.get(requirement.role, 0) + requirement.count
    if sum(counts.values()) > len({item.user_id for item in candidates}):
        raise HTTPException(422, "Not enough eligible assignees for requested roles")
    slots = [role for role, count in counts.items() for _ in range(count)]
    if hours < Decimal("0.01") * len(slots):
        raise HTTPException(422, "Not enough remaining hours for requested assignees")
    matched: dict[int, tuple[int, EstimateExecutorOut]] = {}

    def match(slot: int, visited: set[int]) -> bool:
        for candidate in candidates:
            if candidate.role_in_task != slots[slot] or candidate.user_id in visited:
                continue
            visited.add(candidate.user_id)
            previous = matched.get(candidate.user_id)
            if previous is None or match(previous[0], visited):
                matched[candidate.user_id] = (slot, candidate)
                return True
        return False

    for slot in range(len(slots)):
        if not match(slot, set()):
            raise HTTPException(
                422, "Not enough eligible assignees for requested roles"
            )
    selected = [item for _, item in sorted(matched.values(), key=lambda pair: pair[0])]
    share = (hours / len(selected)).quantize(Decimal("0.01"), rounding=ROUND_FLOOR)
    additions = [item.model_copy(update={"planned": share}) for item in selected]
    additions[0].planned += hours - share * len(selected)
    # Keep every requested person while approaching the budget with pairwise transfers.
    for first, second in combinations(additions, 2):
        available = first.planned + second.planned
        target = budget - _planned_budget(additions) + _planned_budget([first, second])
        choices = _pair_allocations(first, second, available, target)
        for first_hours in (Decimal("0.01"), available - Decimal("0.01")):
            choices.append(
                [
                    first.model_copy(update={"planned": first_hours}),
                    second.model_copy(update={"planned": available - first_hours}),
                ]
            )
        best = min(
            [[first, second], *choices],
            key=lambda pair: abs(_planned_budget(pair) - target),
        )
        first.planned, second.planned = best[0].planned, best[1].planned
    return additions


def _candidate_estimates(
    candidate: User, rates: list[ProjectRate]
) -> list[EstimateExecutorOut]:
    roles = [
        (rate.role, rate.hourly_rate) for rate in rates if rate.user_id == candidate.id
    ]
    if not roles and candidate.hourly_rate is not None:
        roles = [("executor", candidate.hourly_rate)]
    return [
        EstimateExecutorOut(
            user_id=candidate.id,
            login=candidate.login,
            name=candidate.name,
            email=candidate.email,
            role_in_task=role,
            hourly_rate=rate,
            hours=Decimal(0),
            planned=Decimal(0),
            is_active=True,
        )
        for role, rate in roles
        if rate >= 0
    ]


class TaskService:
    async def get_overtime_warnings(self, user: User):
        """Return one current warning for each visible project with positive overtime."""
        return await self.task_repo.get_overtime_warnings(user)

    async def export_tasks(
        self, user: User, filters: TaskFilters, user_ids: list[int] | None, format: str
    ) -> bytes:
        """Export the accessible filtered page as CSV or XLSX, preserving list order."""
        page = await self.list_tasks(user, filters, user_ids)
        rows = [
            [
                "ID",
                "Название",
                "Описание",
                "Статус",
                "Приоритет",
                "Срок",
                "Исполнители",
                "Теги",
                "Неудачная оценка",
            ]
        ]
        for task in page.items:
            rows.append(
                [
                    str(task.id),
                    task.title,
                    task.description or "",
                    task.status.value,
                    task.priority.value,
                    _export_due_date(task.due_date, format),
                    ", ".join(
                        executor.name
                        for executor in task.executors
                        if executor.is_active and not executor.removed
                    ),
                    ", ".join(tag.name for tag in task.tags),
                    "Да" if task.estimation_failed else "Нет",
                ]
            )
        if user.role != TenantRole.OWNER:
            rows = [row[:-1] for row in rows]
        if format == "csv":
            output = StringIO(newline="")
            writer = csv.writer(output, delimiter=";")
            writer.writerows([[_csv_text(cell) for cell in row] for row in rows])
            return output.getvalue().encode("utf-8-sig")
        labels = {
            "ids": "ID задач",
            "q": "Поиск",
            "priority": "Приоритет",
            "status": "Статус",
            "deadline": "Срок",
            "tag_ids": "ID тегов",
            "sort_by": "Сортировка",
            "sort_order": "Порядок сортировки",
            "offset": "Пропущено задач",
            "limit": "Размер страницы",
        }
        filter_rows = [["Фильтр", "Значение"]]
        values = filters.model_dump(mode="json")
        for key, label in labels.items():
            value = values[key]
            if filters.ids is not None and key in (
                "q",
                "priority",
                "status",
                "deadline",
                "tag_ids",
            ):
                display = "Не применяется при выборе по ID задач"
            elif isinstance(value, list):
                display = ", ".join(str(item) for item in value) or "Пустая выборка"
            elif value is None or value == "":
                display = "Не задан"
            else:
                display = str(value)
            filter_rows.append([label, display])
        filter_rows.append(
            [
                "ID исполнителей",
                "Не применяется при выборе по ID задач"
                if filters.ids is not None
                else ", ".join(str(item) for item in user_ids)
                if user_ids
                else "Не задан",
            ]
        )
        return _xlsx_workbook(rows, filter_rows)

    async def get_deadline_warnings(self, user: User) -> list[TaskDeadlineWarning]:
        """Return project and remaining-effort conflicts for the user's visible tasks."""
        warnings = [
            TaskDeadlineWarning.model_validate(row)
            for row in await self.task_repo.get_deadline_warnings(user)
        ]
        now = datetime.now(UTC)
        for row in await self.task_repo.get_planned_hours_candidates(user):
            warning = planned_hours_warning(row, now)
            if warning is not None:
                warnings.append(warning)
        return warnings

    async def get_statistics(
        self, user: User, project_id: int | None = None
    ) -> TaskStatisticsOut:
        """Return project-filtered statistics within the active tenant user’s task access."""
        return TaskStatisticsOut.model_validate(
            await self.task_repo.get_statistics(user, datetime.now(UTC), project_id)
        )

    def __init__(
        self,
        task_repo: TaskRepoDeps,
        qualification_repo: QualificationRepoDeps,
        github_label_repo: GithubLabelRepoDeps,
        project_repo: ProjectRepositoryDeps,
    ):
        self.task_repo = task_repo
        self.qualification_repo = qualification_repo
        self.github_label_repo = github_label_repo
        self.project_repo = project_repo

    # ---------- write ----------

    async def update_status(
        self, task_id: int, user: User, dto: UpdateTaskStatusRequest
    ) -> int:
        """Change status for owners or active assignees; reject stale writes."""
        if user.role not in (TenantRole.OWNER, TenantRole.TEAM):
            raise HTTPException(403, "Owner or team access required")
        session = self.task_repo.db_session
        task = await self.task_repo.get_by_id(task_id, user, for_update=True)
        if task is None:
            raise HTTPException(404, "Task not found")
        if user.role != TenantRole.OWNER and not any(
            executor.user_id == user.id
            and executor.tenant_id == user.tenant_id
            and executor.is_active
            and not executor.removed
            for executor in task.executors
        ):
            raise HTTPException(403, "Owner or active assignee access required")
        if task.version != dto.version:
            raise HTTPException(409, "Task version is out of date")
        if task.status == dto.status:
            return task.version
        try:
            session.add(
                TaskActivity(
                    task_id=task.id,
                    tenant_id=user.tenant_id,
                    actor_id=user.id,
                    kind="status",
                    details={"from": task.status.value, "to": dto.status.value},
                )
            )
            task.status = dto.status
            task.updated_at = datetime.now(UTC)
            await self.task_repo.save(task, commit=False)
            version = task.version
            await session.commit()
            return version
        except Exception:
            await session.rollback()
            raise

    async def update_task(
        self, task_id: int, user: User, dto: UpdateTaskRequest
    ) -> int:
        session = self.task_repo.db_session
        task = await self.task_repo.get_by_id(task_id, user, for_update=True)
        if task is None:
            raise HTTPException(404, "Task not found")
        if task.version != dto.version:
            raise HTTPException(409, "Task version is out of date")
        try:
            if task.status != dto.status:
                session.add(
                    TaskActivity(
                        task_id=task.id,
                        tenant_id=user.tenant_id,
                        actor_id=user.id,
                        kind="status",
                        details={"from": task.status.value, "to": dto.status.value},
                    )
                )
            task.updated_at = datetime.now(UTC)
            for field, value in dto.model_dump(
                exclude={"version", "tags", "new_executors"}
            ).items():
                setattr(task, field, value)
            await self._append_executors(task, user, dto.new_executors)
            await self.github_label_repo.clear_task_tags(task_id)
            for name in dict.fromkeys(tag.name for tag in dto.tags):
                await self.github_label_repo.attach_or_create(
                    task_id, user.tenant_id, name, commit=False
                )
            await self.task_repo.save(task, commit=False)
            version = task.version
            await session.commit()
            return version
        except Exception:
            await session.rollback()
            raise

    async def update_project(
        self, task_id: int, user: User, project_id: int | None
    ) -> None:
        task = await self.task_repo.get_by_id(task_id, user)
        if task is None:
            raise HTTPException(404, "Task not found")
        if project_id is not None:
            await require_project_in_tenant(
                self.task_repo.db_session, project_id, user.tenant_id
            )
        task.project_id = project_id
        await self.task_repo.save(task)

    async def create_task(
        self,
        tenant_id: int,
        user_id: int,
        dto: CreateTaskRequest,
    ) -> Task:
        session = self.task_repo.db_session
        try:
            if dto.project_id is not None:
                await require_project_in_tenant(session, dto.project_id, tenant_id)
            if dto.executors:
                assignee_ids = {executor.user_id for executor in dto.executors}
                await require_assignees_in_tenant(session, assignee_ids, tenant_id)

            task = Task(
                tenant_id=tenant_id,
                created_by=user_id,
                title=dto.title,
                project_id=dto.project_id,
                description=dto.description,
                status=dto.status,
                priority=dto.priority,
                due_date=dto.due_date,
                estimated_budget=dto.estimated_budget,
                actual_budget=dto.actual_budget,
                estimated_hours=dto.estimated_hours,
                actual_hours=dto.actual_hours,
                note=dto.note,
                task_images=dto.task_images,
                executors=[],
            )
            new_task = await self.task_repo.save(task, commit=False)
            session.add(
                TaskActivity(
                    task_id=new_task.id,
                    tenant_id=tenant_id,
                    actor_id=user_id,
                    kind="status",
                    details={"from": None, "to": dto.status.value},
                )
            )
            for assignment in dto.executors or []:
                session.add(
                    TaskActivity(
                        task_id=new_task.id,
                        tenant_id=tenant_id,
                        actor_id=user_id,
                        kind="assigned",
                        details={
                            "user_id": assignment.user_id,
                            "role": assignment.role_in_task,
                            "name": assignment.login,
                        },
                    )
                )
            for tag in dto.tags or []:
                await self.github_label_repo.attach_or_create(
                    new_task.id, tenant_id, tag.name, commit=False
                )
            if dto.executors:
                executors = await self._create_executors(
                    new_task, user_id, dto.executors
                )
                session.add_all(executors)

            await session.commit()
            return new_task
        except Exception:
            await session.rollback()
            raise

    async def _create_executors(
        self, task: Task, assigned_by: int, assignments: list[CreateTaskExecutor]
    ) -> list[Executor]:
        assignment_pairs = [
            (assignment.user_id, assignment.role_in_task)
            for assignment in assignments
        ]
        existing_pairs = [
            (assignment.user_id, assignment.role_in_task)
            for assignment in task.executors
        ]
        qualified = await self.qualification_repo.get_qualified_roles(
            task.tenant_id, {user_id for user_id, _ in assignment_pairs}
        )
        require_qualified_roles(
            assignment_pairs,
            qualified,
            existing_pairs,
        )
        executors = []
        for assignment in assignments:
            hourly_rate = await self.project_repo.get_hourly_rate(
                task.tenant_id,
                task.project_id,
                assignment.user_id,
                assignment.role_in_task,
            )
            executors.append(
                Executor(
                    user_id=assignment.user_id,
                    task_id=task.id,
                    tenant_id=task.tenant_id,
                    role_in_task=assignment.role_in_task,
                    hours=assignment.hours,
                    planned=assignment.planned,
                    hourly_rate=hourly_rate,
                    assigned_by=assigned_by,
                    is_active=True,
                    removed=False,
                )
            )
        return executors

    async def _append_executors(
        self, task: Task, user: User, assignments: list[CreateTaskExecutor]
    ) -> None:
        if not assignments:
            return
        ids = {assignment.user_id for assignment in assignments}
        keys = {
            (assignment.user_id, assignment.role_in_task) for assignment in assignments
        }
        if len(keys) != len(assignments):
            raise HTTPException(422, "Duplicate assignee")
        if keys & {
            (assignment.user_id, assignment.role_in_task)
            for assignment in task.executors
        }:
            raise HTTPException(409, "Assignee already exists; refresh the task")
        session = self.task_repo.db_session
        await require_assignees_in_tenant(session, ids, user.tenant_id)
        session.add_all(await self._create_executors(task, user.id, assignments))
        for assignment in assignments:
            session.add(
                TaskActivity(
                    task_id=task.id,
                    tenant_id=user.tenant_id,
                    actor_id=user.id,
                    kind="assigned",
                    details={
                        "user_id": assignment.user_id,
                        "role": assignment.role_in_task,
                    },
                )
            )

    async def fit_estimate(
        self, user: User, dto: FitEstimateRequest
    ) -> FitEstimateResponse:
        """Preview requested role counts or default singles/pairs without writing.

        Preserve fixed estimates; reject inaccessible, stale or unfillable requests.
        """
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        project_id = dto.project_id
        saved: list[Executor] = []
        if dto.task_id is not None:
            task = await self.task_repo.get_by_id(dto.task_id, user)
            if task is None:
                raise HTTPException(404, "Task not found")
            if dto.version != task.version:
                raise HTTPException(409, "Task version is out of date")
            project_id = task.project_id
            saved = task.executors
        project = None
        if project_id is not None:
            project = await require_project_in_tenant(
                self.task_repo.db_session, project_id, user.tenant_id
            )

        excluded = {assignment.user_id for assignment in saved}
        draft_ids = {assignment.user_id for assignment in dto.draft_executors}
        draft_keys = {
            (assignment.user_id, assignment.role_in_task)
            for assignment in dto.draft_executors
        }
        if len(draft_keys) != len(dto.draft_executors):
            raise HTTPException(422, "Duplicate assignee")
        if draft_keys & {
            (assignment.user_id, assignment.role_in_task) for assignment in saved
        }:
            raise HTTPException(409, "Assignee already exists; refresh the task")
        if draft_ids:
            await require_assignees_in_tenant(
                self.task_repo.db_session, draft_ids, user.tenant_id
            )
        excluded |= draft_ids
        hours = sum(
            (assignment.planned or Decimal(0) for assignment in saved), Decimal(0)
        )
        budget = _planned_budget(saved)
        for assignment in dto.draft_executors:
            rate = await self.project_repo.get_hourly_rate(
                user.tenant_id, project_id, assignment.user_id, assignment.role_in_task
            )
            hours += assignment.planned
            budget += assignment.planned * (rate or 0)

        remaining = dto.estimated_hours - hours
        candidates = []
        qualification = (
            dto.qualification if settings.FIT_ESTIMATE_QUALIFICATION_ENABLED else None
        )
        coefficients: dict[tuple[str, int | None], Decimal] = {}
        if (
            settings.FIT_ESTIMATE_QUALIFICATION_ENABLED
            and project is not None
            and project.qualification_settings
        ):
            project_settings = ProjectQualificationSettings.model_validate(
                project.qualification_settings
            )
            if (
                project_settings.mode == "coefficients"
                and project_settings.coefficients
            ):
                qualification = qualification or EstimateQualification()
                coefficients = {
                    (entry.role, entry.level): entry.coefficient
                    for entry in project_settings.coefficients
                }
        rates = (
            await self.project_repo.list_project_rates(project_id)
            if project_id is not None
            else []
        )
        for candidate in await self.task_repo.get_estimate_candidates(user.tenant_id):
            if candidate.id in excluded:
                continue
            estimates = _candidate_estimates(candidate, rates)
            if qualification:
                levels = {
                    entry["role"]: entry["level"] for entry in candidate.qualifications
                }
                estimates = [
                    qualified
                    for estimate in estimates
                    for qualified in _qualified_estimates(
                        [estimate],
                        levels.get(estimate.role_in_task),
                        qualification,
                        coefficients,
                    )
                ]
            candidates.extend(estimates)
        if qualification:
            candidates.sort(
                key=lambda item: (
                    _qualification_score([item]),
                    item.user_id,
                    item.role_in_task,
                )
            )

        additions = (
            _required_additions(
                candidates,
                dto.role_requirements,
                remaining,
                dto.estimated_budget - budget,
            )
            if dto.role_requirements
            else _best_additions(candidates, remaining, dto.estimated_budget - budget)
        )
        hours += sum((item.planned for item in additions), Decimal(0))
        budget += _planned_budget(additions)
        return FitEstimateResponse(
            additions=additions,
            planned_hours=hours,
            planned_budget=budget,
            hours_delta=hours - dto.estimated_hours,
            budget_delta=budget - dto.estimated_budget,
            exact=hours == dto.estimated_hours and budget == dto.estimated_budget,
        )

    async def list_activity(self, task_id: int, user: User):
        """Return task activity; raise 404 for inaccessible tasks."""
        from app.task.schema import TaskActivityOut

        if await self.task_repo.get_by_id(task_id, user) is None:
            raise HTTPException(404, "Task not found")
        rows = await self.task_repo.list_activity(task_id, user)
        return [
            TaskActivityOut(
                id=event.id,
                actor_id=event.actor_id,
                actor_name=name,
                kind=event.kind,
                details=event.details,
                created_at=event.created_at,
                can_allow_hours_edit=(
                    event.kind == "hours_added"
                    and user.role == TenantRole.OWNER
                    and not event.details.get("edit_allowed", False)
                ),
                can_edit_hours=(
                    event.kind == "hours_added"
                    and user.role in (TenantRole.OWNER, TenantRole.TEAM)
                    and event.details.get("user_id") == user.id
                    and event.details.get("edit_allowed", False)
                ),
            )
            for event, name in rows
            if not (
                user.role != TenantRole.OWNER
                and event.kind in ("estimation_failed", "estimation_failed_cleared")
            )
            if not (
                user.role == TenantRole.CLIENT and event.kind == "planned_hours_review"
            )
            if not (
                user.role == TenantRole.CLIENT
                and event.kind == "status"
                and "BACKLOG" in (event.details.get("from"), event.details.get("to"))
            )
        ]

    async def mark_estimation_failed(
        self, task_id: int, user: User, failed: bool = True
    ) -> None:
        """Set or clear the estimate flag; reject forbidden or inaccessible tasks."""
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        session = self.task_repo.db_session
        try:
            task = await self.task_repo.get_by_id(task_id, user, for_update=True)
            if task is None:
                raise HTTPException(404, "Task not found")
            if task.estimation_failed == failed:
                return
            task.estimation_failed = failed
            task.updated_at = datetime.now(UTC)
            session.add(
                TaskActivity(
                    task_id=task.id,
                    tenant_id=user.tenant_id,
                    actor_id=user.id,
                    kind="estimation_failed" if failed else "estimation_failed_cleared",
                    details={},
                )
            )
            await self.task_repo.save(task, commit=False)
            await session.commit()
        except Exception:
            await session.rollback()
            raise

    async def add_comment(self, task_id: int, user: User, text: str) -> None:
        """Persist a comment for a visible task, or raise 404/422."""
        if not text.strip():
            raise HTTPException(422, "Comment cannot be empty")
        if await self.task_repo.get_by_id(task_id, user) is None:
            raise HTTPException(404, "Task not found")
        session = self.task_repo.db_session
        session.add(
            TaskActivity(
                task_id=task_id,
                tenant_id=user.tenant_id,
                actor_id=user.id,
                kind="comment",
                details={"text": text.strip()},
            )
        )
        await session.commit()

    # ---------- read ----------

    async def get_task(self, task_id: int, user: User) -> TaskOut:
        task = await self.task_repo.get_by_id(task_id, user)
        if task is None:
            raise HTTPException(404, "Task not found")
        totals = await self.task_repo.get_executor_totals_by_task_ids(
            [task.id], user.tenant_id
        )
        gaps = await self.task_repo.get_missing_knowledge_counts(user, [task.id])
        threshold = await self.task_repo.get_knowledge_risk_threshold(user)
        count = gaps.get(task.id, 0)
        return TaskOut.model_validate(task).model_copy(
            update={
                **{
                    key: value or None for key, value in totals.get(task.id, {}).items()
                },
                "missing_knowledge_count": count,
                "estimation_failed": (
                    task.estimation_failed if user.role == TenantRole.OWNER else None
                ),
                "knowledge_high_risk": count >= threshold,
            }
        )

    async def list_tasks(
        self,
        user: User,
        filters: TaskFilters,
        user_ids: list[int] | None = None,
    ) -> TasksOut:
        items = await self.task_repo.list_tasks(user, filters, user_ids)
        total = await self.task_repo.count(user, filters, user_ids)
        totals = await self.task_repo.get_executor_totals_by_task_ids(
            [task.id for task in items], user.tenant_id
        )

        gaps = await self.task_repo.get_missing_knowledge_counts(
            user, [task.id for task in items]
        )
        threshold = await self.task_repo.get_knowledge_risk_threshold(user)
        zero = Decimal(0)
        enriched: list[TaskOut] = []
        total_planned = zero
        total_hours = zero

        for task in items:
            task_totals = totals.get(task.id, {})
            total_planned += task_totals.get("executors_estimated_hours", zero)
            total_hours += task_totals.get("executors_actual_hours", zero)

            enriched.append(
                TaskOut.model_validate(task).model_copy(
                    update={
                        **{key: value or None for key, value in task_totals.items()},
                        "missing_knowledge_count": gaps.get(task.id, 0),
                        "estimation_failed": (
                            task.estimation_failed
                            if user.role == TenantRole.OWNER
                            else None
                        ),
                        "knowledge_high_risk": gaps.get(task.id, 0) >= threshold,
                    }
                )
            )

        return TasksOut(
            items=enriched,
            total=total,
            limit=filters.limit,
            offset=filters.offset,
            total_planned=total_planned,
            total_hours=total_hours,
        )

    async def list_my_tasks(
        self,
        user: User,
        filters: TaskFilters,
    ) -> TasksOut:
        return await self.list_tasks(
            user=user,
            filters=filters,
            user_ids=[user.id],
        )

    async def get_filter_assignees(self, user: User) -> list[UserShortOut]:
        data = await self.task_repo.get_filter_assignees(user)
        return [
            UserShortOut(
                user_id=e.id,
                login=e.login,
                email=e.email,
                name=e.name,
            )
            for e in data
        ]

    async def get_filter_tags(self, user: User) -> list[GithubLabel]:
        return await self.task_repo.get_filter_tags(user)


def get_task_service(
    task_repo: TaskRepoDeps,
    qualification_repo: QualificationRepoDeps,
    github_label_repo: GithubLabelRepoDeps,
    project_repo: ProjectRepositoryDeps,
) -> TaskService:
    return TaskService(task_repo, qualification_repo, github_label_repo, project_repo)


TaskServiceDeps = Annotated[TaskService, Depends(get_task_service)]
