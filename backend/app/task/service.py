import asyncio
import csv
import logging
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal
from functools import partial
from io import BytesIO, StringIO
from itertools import combinations
from typing import Annotated
from urllib.parse import unquote, urlparse
from uuid import uuid4
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, ZipFile

from app.executor.models import Executor
from app.executor.repository import QualificationRepoDeps
from app.github_label.models import GithubLabel
from app.github_label.repository import GithubLabelRepoDeps
from app.notification.repository import (
    sync_budget_overrun_notification,
    sync_task_deadline_notifications,
)
from app.project.models import Project, ProjectRate
from app.project.repository import ProjectRepositoryDeps
from app.project.schema import (
    ProjectQualificationCoefficient,
    ProjectQualificationSettings,
)
from app.shared.minio_client import MinioClientDeps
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
    ExecutorShortOut,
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
from fastapi import Depends, HTTPException, UploadFile
from minio import Minio
from minio.error import S3Error

from .repository import TaskRepoDeps

logger = logging.getLogger()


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


def _is_excel_date_cell(
    row_index: int, column_index: int, value: str, date_column: int | None
) -> bool:
    return row_index > 0 and column_index == date_column and bool(value)


def _write_excel_date_cell(row, value: str) -> None:
    cell = SubElement(row, "c", s="1")
    SubElement(cell, "v").text = value


def _write_excel_text_cell(row, value: str) -> None:
    cell = SubElement(row, "c", t="inlineStr", s="0")
    text = SubElement(SubElement(cell, "is"), "t", {"xml:space": "preserve"})
    text.text = _xml_text(value)


def _write_excel_row(
    row, row_index: int, values: list[str], date_column: int | None
) -> None:
    for column_index, value in enumerate(values):
        if _is_excel_date_cell(row_index, column_index, value, date_column):
            _write_excel_date_cell(row, value)
        else:
            _write_excel_text_cell(row, value)


def _is_current_executor(executor: Executor) -> bool:
    return executor.is_active and not executor.removed


def _latest_executor_assignments(executors: list[Executor]) -> list[Executor]:
    latest: dict[tuple[int, str], Executor] = {}
    for executor in executors:
        key = (executor.user_id, executor.role_in_task)
        previous = latest.get(key)
        if previous is None or (executor.assigned_at, executor.id) > (
            previous.assigned_at,
            previous.id,
        ):
            latest[key] = executor
    return list(latest.values())


def _task_export_row(task: Task, format: str) -> list[str]:
    return [
        str(task.id),
        task.title,
        task.description or "",
        task.status.value,
        task.priority.value,
        _export_due_date(task.due_date, format),
        ", ".join(
            executor.name
            for executor in task.executors
            if _is_current_executor(executor)
        ),
        ", ".join(tag.name for tag in task.tags),
        "Да" if task.estimation_failed else "Нет",
    ]


def _export_tasks_csv(rows: list[list[str]]) -> bytes:
    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerows([[_csv_text(cell) for cell in row] for row in rows])
    return output.getvalue().encode("utf-8-sig")


def _filter_is_ignored_by_ids(filters: TaskFilters, key: str) -> bool:
    ignored_keys = {"q", "priority", "status", "deadline", "tag_ids"}
    return filters.ids is not None and key in ignored_keys


def _filter_display_value(filters: TaskFilters, key: str, value) -> str:
    if _filter_is_ignored_by_ids(filters, key):
        return "Не применяется при выборе по ID задач"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) or "Пустая выборка"
    if value is None or value == "":
        return "Не задан"
    return str(value)


def _display_user_ids(filters: TaskFilters, user_ids: list[int] | None) -> str:
    if filters.ids is not None:
        return "Не применяется при выборе по ID задач"
    if not user_ids:
        return "Не задан"
    return ", ".join(str(item) for item in user_ids)


def _task_export_filter_rows(
    filters: TaskFilters, user_ids: list[int] | None
) -> list[list[str]]:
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
    values = filters.model_dump(mode="json")
    filter_rows = [["Фильтр", "Значение"]]
    for key, label in labels.items():
        filter_rows.append([label, _filter_display_value(filters, key, values[key])])
    filter_rows.append(["ID исполнителей", _display_user_ids(filters, user_ids)])
    return filter_rows


def _is_current_task_assignee(executor: Executor, user: User) -> bool:
    return (
        executor.user_id == user.id
        and executor.tenant_id == user.tenant_id
        and executor.is_active
        and not executor.removed
    )


def _has_current_task_assignment(task: Task, user: User) -> bool:
    return any(_is_current_task_assignee(executor, user) for executor in task.executors)


def _xlsx_sheet(
    rows: list[list[str]], *, task_filters: bool = False, date_column: int | None = None
) -> bytes:
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = Element("worksheet", xmlns=namespace)
    data = SubElement(sheet, "sheetData")
    for row_index, values in enumerate(rows):
        row = SubElement(data, "row")
        _write_excel_row(row, row_index, values, date_column)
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
    if _qualification_is_below_minimum(level, policy.minimum_level):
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


def _qualification_is_below_minimum(
    level: int | None, minimum_level: int | None
) -> bool:
    if minimum_level is None:
        return False
    return level is None or level < minimum_level


def _qualification_score(choice: list[EstimateExecutorOut]) -> Decimal:
    # Normalize across people so adding a person cannot improve the score alone.
    scores = [item.qualification.score for item in choice if item.qualification]
    return -sum(scores, Decimal(0)) / len(scores) if scores else Decimal(0)


def _uses_project_qualification_settings(project: Project | None) -> bool:
    return (
        settings.FIT_ESTIMATE_QUALIFICATION_ENABLED
        and project is not None
        and bool(project.qualification_settings)
    )


def _has_project_coefficients(settings: ProjectQualificationSettings) -> bool:
    return settings.mode == "coefficients" and bool(settings.coefficients)


def _project_coefficients(
    entries: list[ProjectQualificationCoefficient],
) -> dict[tuple[str, int | None], Decimal]:
    return {(entry.role, entry.level): entry.coefficient for entry in entries}


def _apply_project_coefficients(
    qualification: EstimateQualification | None,
    entries: list[ProjectQualificationCoefficient],
) -> tuple[EstimateQualification, dict[tuple[str, int | None], Decimal]]:
    if qualification is None:
        qualification = EstimateQualification()
    return qualification, _project_coefficients(entries)


def _filter_candidate_qualifications(
    candidate: User,
    estimates: list[EstimateExecutorOut],
    qualification: EstimateQualification,
    coefficients: dict[tuple[str, int | None], Decimal],
) -> list[EstimateExecutorOut]:
    levels = {entry["role"]: entry["level"] for entry in candidate.qualifications}
    qualified_estimates = []
    for estimate in estimates:
        qualified_estimates.extend(
            _qualified_estimates(
                [estimate],
                levels.get(estimate.role_in_task),
                qualification,
                coefficients,
            )
        )
    return qualified_estimates


def _qualified_candidate_sort_key(item: EstimateExecutorOut) -> tuple:
    return (_qualification_score([item]), item.user_id, item.role_in_task)


def _sort_qualified_candidates(candidates: list[EstimateExecutorOut]) -> None:
    candidates.sort(key=_qualified_candidate_sort_key)


def _select_estimate_additions(
    candidates: list[EstimateExecutorOut],
    requirements: list[EstimateRoleRequirement],
    hours: Decimal,
    budget: Decimal,
) -> list[EstimateExecutorOut]:
    if requirements:
        return _required_additions(candidates, requirements, hours, budget)
    return _best_additions(candidates, hours, budget)


def _estimate_choice_score(choice: list[EstimateExecutorOut], budget: Decimal) -> tuple:
    return (
        abs(_planned_budget(choice) - budget),
        _qualification_score(choice),
        len(choice),
        tuple((item.user_id, item.role_in_task) for item in choice),
    )


def _best_additions(
    candidates: list[EstimateExecutorOut], hours: Decimal, budget: Decimal
) -> list[EstimateExecutorOut]:
    if hours <= 0 or not candidates:
        return []
    score = partial(_estimate_choice_score, budget=budget)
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
    for slot in range(len(slots)):
        if not _match_role_slot(slot, slots, candidates, matched, set()):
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


def _match_role_slot(
    slot: int,
    slots: list[str],
    candidates: list[EstimateExecutorOut],
    matched: dict[tuple[int, str], tuple[int, EstimateExecutorOut]],
    visited: set[tuple[int, str]],
) -> bool:
    for candidate in candidates:
        if not _is_candidate_for_role_slot(candidate, slots[slot], visited):
            continue
        candidate_key = (candidate.user_id, candidate.role_in_task)
        visited.add(candidate_key)
        previous = matched.get(candidate_key)
        if previous is not None and not _match_role_slot(
            previous[0], slots, candidates, matched, visited
        ):
            continue
        matched[candidate_key] = (slot, candidate)
        return True
    return False


def _is_candidate_for_role_slot(
    candidate: EstimateExecutorOut,
    role: str,
    visited: set[tuple[int, str]],
) -> bool:
    candidate_key = (candidate.user_id, candidate.role_in_task)
    return candidate.role_in_task == role and candidate_key not in visited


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
    def __init__(
        self,
        task_repo: TaskRepoDeps,
        qualification_repo: QualificationRepoDeps,
        github_label_repo: GithubLabelRepoDeps,
        project_repo: ProjectRepositoryDeps,
        minio_client: Minio | None = None,
    ):
        self.task_repo = task_repo
        self.qualification_repo = qualification_repo
        self.github_label_repo = github_label_repo
        self.project_repo = project_repo
        self.minio_client = minio_client

    def _get_minio_client(self) -> Minio:
        if self.minio_client is None:
            if not settings.MINIO_API_URL:
                raise HTTPException(503, "Image storage is not configured")
            self.minio_client = Minio(
                settings.MINIO_API_URL,
                access_key=settings.MINIO_ACCESS_KEY or None,
                secret_key=settings.MINIO_SECRET_KEY or None,
                secure=settings.MINIO_SECURE,
            )
        return self.minio_client

    @staticmethod
    def _task_image_key(reference: str, task_id: int, tenant_id: int) -> str | None:
        scope = f"tenants/{tenant_id}/tasks/{task_id}/"
        if reference.startswith(scope):
            return reference
        endpoint = settings.MINIO_API_URL.rstrip("/")
        if not endpoint.startswith(("http://", "https://")):
            endpoint = f"{'https' if settings.MINIO_SECURE else 'http'}://{endpoint}"
        object_base = f"{endpoint}/{settings.TASK_IMAGES_BUCKET_NAME}"
        parsed_url = urlparse(reference)
        parsed_base = urlparse(object_base)
        if (parsed_url.scheme, parsed_url.netloc) != (
            parsed_base.scheme,
            parsed_base.netloc,
        ):
            return None
        key = unquote(parsed_url.path.removeprefix(parsed_base.path).lstrip("/"))
        return key if key.startswith(scope) else None

    async def _presign_task_images(self, images: list[str] | None, task_id: int, tenant_id: int) -> list[str] | None:
        if images is None:
            return None
        client = self._get_minio_client()
        result: list[str] = []
        for image in images:
            key = self._task_image_key(image, task_id, tenant_id)
            if key is None:
                result.append(image)
                continue
            result.append(
                await asyncio.to_thread(
                    client.presigned_get_object,
                    settings.TASK_IMAGES_BUCKET_NAME,
                    key,
                    expires=timedelta(hours=1),
                )
            )
        return result

    async def _delete_task_image_objects(
        self, keys: list[str]
    ) -> None:
        if not keys:
            return
        minio_client = self._get_minio_client()
        for key in keys:
            await asyncio.to_thread(
                minio_client.remove_object,
                settings.TASK_IMAGES_BUCKET_NAME,
                key,
            )

    async def upload_task_image(
        self, task_id: int, user: User, image: UploadFile
    ) -> str:
        """Store a validated task image in tenant-scoped S3 storage."""
        if image.content_type not in {
            "image/jpeg",
            "image/png",
            "image/gif",
            "image/webp",
        }:
            raise HTTPException(422, "Unsupported image type")
        if not settings.TASK_IMAGES_BUCKET_NAME or not settings.MINIO_API_URL:
            raise HTTPException(503, "Image storage is not configured")
        content = await image.read(10 * 1024 * 1024 + 1)
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(413, "Image exceeds 10 MiB")
        extension = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/gif": "gif",
            "image/webp": "webp",
        }[image.content_type]
        key = f"tenants/{user.tenant_id}/tasks/{task_id}/{uuid4().hex}.{extension}"
        try:
            minio_client = self._get_minio_client()
            exists = await asyncio.to_thread(
                minio_client.bucket_exists, settings.TASK_IMAGES_BUCKET_NAME
            )
            if not exists:
                await asyncio.to_thread(
                    minio_client.make_bucket, settings.TASK_IMAGES_BUCKET_NAME
                )
            await asyncio.to_thread(
                minio_client.put_object,
                settings.TASK_IMAGES_BUCKET_NAME,
                key,
                BytesIO(content),
                len(content),
                content_type=image.content_type,
            )
        except S3Error as error:
            logger.error(error)
            raise HTTPException(502, "Image storage failed") from error
        task = await self.task_repo.get_by_id(task_id, user, for_update=True)
        if task is None:
            raise HTTPException(404, "Task not found")
        try:
            task.task_images = [*(task.task_images or []), key]
            await self.task_repo.db_session.commit()
        except Exception:
            await self.task_repo.db_session.rollback()
            raise
        return (
            await asyncio.to_thread(
                minio_client.presigned_get_object,
                settings.TASK_IMAGES_BUCKET_NAME,
                key,
                expires=timedelta(hours=1),
            )
        )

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
        rows.extend(_task_export_row(task, format) for task in page.items)
        if user.role != TenantRole.OWNER:
            rows = [row[:-1] for row in rows]
        if format == "csv":
            return _export_tasks_csv(rows)
        filter_rows = _task_export_filter_rows(filters, user_ids)
        return _xlsx_workbook(rows, filter_rows)

    async def get_deadline_warnings(self, user: User) -> list[TaskDeadlineWarning]:
        """Return project and remaining-effort conflicts for the user's visible tasks."""
        warnings = [
            TaskDeadlineWarning.model_validate(row)
            for row in await self.task_repo.get_deadline_warnings(user)
        ]
        tenant_timezone = await self.task_repo.get_tenant_timezone(user)
        for warning in warnings:
            warning.timezone = tenant_timezone
        now = datetime.now(UTC)
        for row in await self.task_repo.get_planned_hours_candidates(user):
            warning = planned_hours_warning(row, now)
            if warning is not None:
                warning.timezone = tenant_timezone
                warnings.append(warning)
        if user.role == TenantRole.OWNER:
            await sync_task_deadline_notifications(
                self.task_repo.db_session, user, warnings
            )
            await self.task_repo.db_session.commit()
        return warnings

    async def get_statistics(
        self, user: User, project_id: int | None = None
    ) -> TaskStatisticsOut:
        """Return project-filtered statistics within the active tenant user’s task access."""
        return TaskStatisticsOut.model_validate(
            await self.task_repo.get_statistics(user, datetime.now(UTC), project_id)
        )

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
        if user.role != TenantRole.OWNER and not _has_current_task_assignment(
            task, user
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
        new_image_references: list[str] = []
        new_image_keys: set[str] = set()
        for reference in dto.task_images or []:
            key = self._task_image_key(reference, task_id, user.tenant_id)
            normalized_reference = key if key is not None else reference
            new_image_references.append(normalized_reference)
            if key is not None:
                new_image_keys.add(key)
        removed_image_keys = {
            key
            for reference in task.task_images or []
            if (key := self._task_image_key(reference, task_id, user.tenant_id))
            is not None
            and key not in new_image_keys
        }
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
            task.task_images = new_image_references
            await self._append_executors(task, user, dto.new_executors)
            await self.github_label_repo.clear_task_tags(task_id)
            for name in dict.fromkeys(tag.name for tag in dto.tags):
                await self.github_label_repo.attach_or_create(
                    task_id, user.tenant_id, name, commit=False
                )
            await self.task_repo.save(task, commit=False)
            if task.project_id is not None:
                await sync_budget_overrun_notification(
                    session, task.project_id, user.tenant_id
                )
            version = task.version
            await session.commit()
            try:
                await self._delete_task_image_objects(
                    list(removed_image_keys)
                )
            except S3Error:
                pass
            return version
        except Exception:
            await session.rollback()
            raise

    async def update_project(
        self, task_id: int, user: User, project_id: int | None
    ) -> None:
        session = self.task_repo.db_session
        task = await self.task_repo.get_by_id(task_id, user, for_update=True)
        if task is None:
            raise HTTPException(404, "Task not found")
        if project_id is not None:
            await require_project_in_tenant(
                session, project_id, user.tenant_id
            )
        previous_project_id = task.project_id
        task.project_id = project_id
        await self.task_repo.save(task, commit=False)
        for affected_project_id in sorted(
            {previous_project_id, project_id} - {None}
        ):
            await sync_budget_overrun_notification(
                session, affected_project_id, user.tenant_id
            )
        await session.commit()

    async def create_task(
        self,
        tenant_id: int,
        user_id: int,
        dto: CreateTaskRequest,
    ) -> Task:
        try:
            return await self._create_task_flow(tenant_id, user_id, dto)
        except Exception:
            await self.task_repo.db_session.rollback()
            raise

    async def _create_task_flow(
        self, tenant_id: int, user_id: int, dto: CreateTaskRequest
    ) -> Task:
        session = self.task_repo.db_session
        await self._validate_task_creation(tenant_id, dto)
        task = self._build_task(tenant_id, user_id, dto)
        new_task = await self.task_repo.save(task, commit=False)
        self._record_task_creation(new_task, tenant_id, user_id, dto.executors or [])
        await self._attach_task_tags(new_task.id, tenant_id, dto)
        if dto.executors:
            session.add_all(
                await self._create_executors(new_task, user_id, dto.executors)
            )
        if new_task.project_id is not None and new_task.estimated_budget is not None:
            await sync_budget_overrun_notification(
                session, new_task.project_id, tenant_id
            )
        await session.commit()
        return new_task

    async def _validate_task_creation(
        self, tenant_id: int, dto: CreateTaskRequest
    ) -> None:
        session = self.task_repo.db_session
        if dto.project_id is not None:
            await require_project_in_tenant(session, dto.project_id, tenant_id)
        if dto.executors:
            await self._validate_task_assignees(tenant_id, dto.executors)

    async def _validate_task_assignees(
        self, tenant_id: int, assignments: list[CreateTaskExecutor]
    ) -> None:
        assignee_ids = {assignment.user_id for assignment in assignments}
        await require_assignees_in_tenant(
            self.task_repo.db_session, assignee_ids, tenant_id
        )

    @staticmethod
    def _build_task(tenant_id: int, user_id: int, dto: CreateTaskRequest) -> Task:
        return Task(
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

    def _record_task_creation(
        self,
        task: Task,
        tenant_id: int,
        user_id: int,
        assignments: list[CreateTaskExecutor],
    ) -> None:
        session = self.task_repo.db_session
        session.add(
            TaskActivity(
                task_id=task.id,
                tenant_id=tenant_id,
                actor_id=user_id,
                kind="status",
                details={"from": None, "to": task.status.value},
            )
        )
        session.add_all(
            [
                TaskActivity(
                    task_id=task.id,
                    tenant_id=tenant_id,
                    actor_id=user_id,
                    kind="assigned",
                    details={
                        "user_id": assignment.user_id,
                        "role": assignment.role_in_task,
                        "name": assignment.login,
                    },
                )
                for assignment in assignments
            ]
        )

    async def _attach_task_tags(
        self, task_id: int, tenant_id: int, dto: CreateTaskRequest
    ) -> None:
        for tag in dto.tags or []:
            await self.github_label_repo.attach_or_create(
                task_id, tenant_id, tag.name, commit=False
            )

    async def _create_executors(
        self, task: Task, assigned_by: int, assignments: list[CreateTaskExecutor]
    ) -> list[Executor]:
        assignment_pairs = [
            (assignment.user_id, assignment.role_in_task) for assignment in assignments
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
        project_id, saved = await self._load_saved_estimate(user, dto)
        project = await self._load_estimate_project(user, project_id)
        excluded = {
            (assignment.user_id, assignment.role_in_task) for assignment in saved
        }
        draft_ids = {assignment.user_id for assignment in dto.draft_executors}
        draft_keys = {
            (assignment.user_id, assignment.role_in_task)
            for assignment in dto.draft_executors
        }
        await self._validate_draft_estimate_assignments(
            user.tenant_id, draft_ids, saved, dto.draft_executors
        )
        excluded |= draft_keys
        hours, budget = await self._draft_estimate_totals(
            user.tenant_id, project_id, saved, dto.draft_executors
        )
        remaining = dto.estimated_hours - hours
        qualification, coefficients = self._estimate_qualification_policy(dto, project)
        rates = await self._load_estimate_rates(project_id)
        candidates = await self._estimate_candidates(
            user,
            excluded,
            rates,
            qualification,
            coefficients,
        )
        additions = _select_estimate_additions(
            candidates,
            dto.role_requirements,
            remaining,
            dto.estimated_budget - budget,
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

    async def _load_saved_estimate(
        self, user: User, dto: FitEstimateRequest
    ) -> tuple[int | None, list[Executor]]:
        if dto.task_id is None:
            return dto.project_id, []
        task = await self.task_repo.get_by_id(dto.task_id, user)
        if task is None:
            raise HTTPException(404, "Task not found")
        self._ensure_estimate_task_version(task, dto.version)
        return task.project_id, task.executors

    @staticmethod
    def _ensure_estimate_task_version(task: Task, version: int | None) -> None:
        if version != task.version:
            raise HTTPException(409, "Task version is out of date")

    async def _load_estimate_project(
        self, user: User, project_id: int | None
    ) -> Project | None:
        if project_id is None:
            return None
        return await require_project_in_tenant(
            self.task_repo.db_session, project_id, user.tenant_id
        )

    async def _validate_draft_estimate_assignments(
        self,
        tenant_id: int,
        draft_ids: set[int],
        saved: list[Executor],
        draft_assignments: list[CreateTaskExecutor],
    ) -> None:
        draft_keys = {
            (assignment.user_id, assignment.role_in_task)
            for assignment in draft_assignments
        }
        if len(draft_keys) != len(draft_assignments):
            raise HTTPException(422, "Duplicate assignee")
        saved_keys = {
            (assignment.user_id, assignment.role_in_task) for assignment in saved
        }
        if draft_keys & saved_keys:
            raise HTTPException(409, "Assignee already exists; refresh the task")
        if draft_ids:
            await require_assignees_in_tenant(
                self.task_repo.db_session, draft_ids, tenant_id
            )

    async def _draft_estimate_totals(
        self,
        tenant_id: int,
        project_id: int | None,
        saved: list[Executor],
        draft_assignments: list[CreateTaskExecutor],
    ) -> tuple[Decimal, Decimal]:
        hours = sum(
            (assignment.planned or Decimal(0) for assignment in saved), Decimal(0)
        )
        budget = _planned_budget(saved)
        for assignment in draft_assignments:
            rate = await self.project_repo.get_hourly_rate(
                tenant_id, project_id, assignment.user_id, assignment.role_in_task
            )
            hours += assignment.planned
            budget += assignment.planned * (rate or 0)
        return hours, budget

    def _estimate_qualification_policy(
        self, dto: FitEstimateRequest, project: Project | None
    ) -> tuple[EstimateQualification | None, dict[tuple[str, int | None], Decimal]]:
        qualification = None
        if settings.FIT_ESTIMATE_QUALIFICATION_ENABLED:
            qualification = dto.qualification
        coefficients: dict[tuple[str, int | None], Decimal] = {}
        if not _uses_project_qualification_settings(project):
            return qualification, coefficients
        project_settings = ProjectQualificationSettings.model_validate(
            project.qualification_settings
        )
        if _has_project_coefficients(project_settings):
            qualification, coefficients = _apply_project_coefficients(
                qualification, project_settings.coefficients
            )
        return qualification, coefficients

    async def _load_estimate_rates(self, project_id: int | None) -> list[ProjectRate]:
        if project_id is None:
            return []
        return await self.project_repo.list_project_rates(project_id)

    async def _estimate_candidates(
        self,
        user: User,
        excluded: set[tuple[int, str]],
        rates: list[ProjectRate],
        qualification: EstimateQualification | None,
        coefficients: dict[tuple[str, int | None], Decimal],
    ) -> list[EstimateExecutorOut]:
        candidates = []
        for candidate in await self.task_repo.get_estimate_candidates(user.tenant_id):
            estimates = _candidate_estimates(candidate, rates)
            estimates = [
                estimate
                for estimate in estimates
                if (candidate.id, estimate.role_in_task) not in excluded
            ]
            if qualification is not None:
                estimates = _filter_candidate_qualifications(
                    candidate, estimates, qualification, coefficients
                )
            candidates.extend(estimates)
        if qualification is not None:
            _sort_qualified_candidates(candidates)
        return candidates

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
        image_urls = await self._presign_task_images(
            task.task_images, task.id, user.tenant_id
        )
        task_out = TaskOut.model_validate(task)
        return task_out.model_copy(
            update={
                **{
                    key: value or None for key, value in totals.get(task.id, {}).items()
                },
                "missing_knowledge_count": count,
                "estimation_failed": (
                    task.estimation_failed if user.role == TenantRole.OWNER else None
                ),
                "knowledge_high_risk": count >= threshold,
                "executors": (
                    []
                    if user.role == TenantRole.CLIENT
                    else [
                        ExecutorShortOut.model_validate(executor)
                        for executor in _latest_executor_assignments(task.executors)
                    ]
                ),
                "task_images": image_urls,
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

            task_out = TaskOut.model_validate(task)
            enriched.append(
                task_out.model_copy(
                    update={
                        **{key: value or None for key, value in task_totals.items()},
                        "missing_knowledge_count": gaps.get(task.id, 0),
                        "estimation_failed": (
                            task.estimation_failed
                            if user.role == TenantRole.OWNER
                            else None
                        ),
                        "knowledge_high_risk": gaps.get(task.id, 0) >= threshold,
                        "executors": (
                            []
                            if user.role == TenantRole.CLIENT
                            else [
                                ExecutorShortOut.model_validate(executor)
                                for executor in _latest_executor_assignments(
                                    task.executors
                                )
                            ]
                        ),
                        "task_images": await self._presign_task_images(
                            task.task_images, task.id, user.tenant_id
                        ),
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
    minio_client: MinioClientDeps,
) -> TaskService:
    return TaskService(
        task_repo, qualification_repo, github_label_repo, project_repo, minio_client
    )


TaskServiceDeps = Annotated[TaskService, Depends(get_task_service)]
