import asyncio
from datetime import UTC, datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

import pytest

from app.task.models import Priority, Status
from app.task.schema import TaskDeadline, TaskFilters
from app.task.service import TaskService, _export_due_date, _xlsx_workbook
from app.user.models import TenantRole


@pytest.mark.parametrize(
    "role,column", [(TenantRole.OWNER, "I"), (TenantRole.CLIENT, "H")]
)
def test_excel_styles_and_contains_filters(role, column):
    task = SimpleNamespace(
        id=1,
        title="Задача",
        description=None,
        status=Status.IN_PROGRESS,
        priority=Priority.high,
        due_date=datetime(2026, 12, 1, 22, 30, tzinfo=UTC),
        executors=[
            SimpleNamespace(name="Анна", is_active=True, removed=False),
            SimpleNamespace(name="Борис", is_active=True, removed=False),
        ],
        tags=[SimpleNamespace(name="backend"), SimpleNamespace(name="urgent")],
        estimation_failed=False,
    )
    service = TaskService(None, None, None, None)
    service.list_tasks = AsyncMock(return_value=SimpleNamespace(items=[task]))
    content = asyncio.run(
        service.export_tasks(SimpleNamespace(role=role), TaskFilters(), None, "excel")
    )
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(BytesIO(content)) as archive:
        sheet = fromstring(archive.read("xl/worksheets/sheet1.xml"))
        assert sheet.find("s:autoFilter", ns).attrib["ref"] == f"A1:{column}2"
        assert all(cell.attrib["s"] == "0" for cell in sheet.findall(".//s:c", ns))
        texts = [cell.text for cell in sheet.findall(".//s:t", ns)]
        assert "02.12.2026 01:30 МСК" in texts
        assert "Анна, Борис" in texts
        assert "backend, urgent" in texts
        styles = fromstring(archive.read("xl/styles.xml"))
        alignment = styles.find("s:cellXfs/s:xf/s:alignment", ns)
        assert alignment.attrib["horizontal"] == "center"
        assert alignment.attrib["vertical"] == "center"
        assert (
            'Target="styles.xml"' in archive.read("xl/_rels/workbook.xml.rels").decode()
        )
        assert "/xl/styles.xml" in archive.read("[Content_Types].xml").decode()


@pytest.mark.parametrize(
    "value",
    [
        datetime(2026, 12, 1, 22, 30, tzinfo=UTC).replace(tzinfo=None),
        datetime(2026, 12, 1, 22, 30, tzinfo=UTC),
        datetime(2026, 12, 2, 3, 30, tzinfo=timezone(timedelta(hours=5))),
    ],
)
def test_excel_deadlines_use_moscow_time(value):
    assert _export_due_date(value, "excel") == "02.12.2026 01:30 МСК"
    assert _export_due_date(value, "csv") == value.isoformat()


def test_excel_empty_selection_has_filters_and_blank_deadlines():
    assert _export_due_date(None, "excel") == ""
    with ZipFile(
        BytesIO(_xlsx_workbook([["ID", "Название"]], [["Фильтр", "Значение"]]))
    ) as archive:
        sheet = fromstring(archive.read("xl/worksheets/sheet1.xml"))
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        assert sheet.find("s:autoFilter", ns).attrib["ref"] == "A1:B1"


def test_excel_export_includes_applied_filters_and_pagination():
    service = TaskService(None, None, None, None)
    service.list_tasks = AsyncMock(return_value=SimpleNamespace(items=[]))
    user = SimpleNamespace(role=TenantRole.OWNER)
    filters = TaskFilters(
        q="=release & review",
        priority=[Priority.high],
        status=[Status.IN_PROGRESS],
        deadline=[TaskDeadline.overdue],
        tag_ids=[3, 4],
        offset=20,
        limit=10,
    )

    result = asyncio.run(service.export_tasks(user, filters, [7, 8], "excel"))

    service.list_tasks.assert_awaited_once_with(user, filters, [7, 8])
    namespace = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(BytesIO(result)) as archive:
        workbook = fromstring(archive.read("xl/workbook.xml"))
        assert [
            sheet.attrib["name"]
            for sheet in workbook.findall("s:sheets/s:sheet", namespace)
        ] == ["Задачи", "Фильтры"]
        sheet = fromstring(archive.read("xl/worksheets/sheet2.xml"))
        rows = [
            [cell.text for cell in row.findall("s:c/s:is/s:t", namespace)]
            for row in sheet.findall("s:sheetData/s:row", namespace)
        ]
        values = dict(rows[1:])
        assert values == {
            "ID задач": "Не задан",
            "Поиск": "=release & review",
            "Приоритет": "high",
            "Статус": "IN_PROGRESS",
            "Срок": "overdue",
            "ID тегов": "3, 4",
            "Сортировка": "created_at",
            "Порядок сортировки": "desc",
            "Пропущено задач": "20",
            "Размер страницы": "10",
            "ID исполнителей": "7, 8",
        }
        assert sheet.findall(".//s:f", namespace) == []
        assert "sheet2.xml" in archive.read("xl/_rels/workbook.xml.rels").decode()
        assert (
            "/xl/worksheets/sheet2.xml" in archive.read("[Content_Types].xml").decode()
        )


def test_csv_export_keeps_only_task_rows():
    service = TaskService(None, None, None, None)
    service.list_tasks = AsyncMock(return_value=SimpleNamespace(items=[]))
    content = asyncio.run(
        service.export_tasks(
            SimpleNamespace(role=TenantRole.CLIENT), TaskFilters(), None, "csv"
        )
    ).decode("utf-8-sig")
    assert len(content.splitlines()) == 1
    assert "Фильтр" not in content
    assert "Неудачная оценка" not in content


def test_excel_id_selection_reports_other_filters():
    service = TaskService(None, None, None, None)
    service.list_tasks = AsyncMock(return_value=SimpleNamespace(items=[]))
    content = asyncio.run(
        service.export_tasks(
            SimpleNamespace(role=TenantRole.OWNER),
            TaskFilters(ids=[11, 22], q="ignored"),
            [7],
            "excel",
        )
    )
    with ZipFile(BytesIO(content)) as archive:
        sheet = archive.read("xl/worksheets/sheet2.xml").decode()
        assert "11, 22" in sheet
        assert "Не применяется при выборе по ID задач" not in sheet
        assert "ignored" in sheet
        assert ">7<" in sheet
