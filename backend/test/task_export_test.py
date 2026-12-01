import asyncio
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

from app.task.models import Priority, Status
from app.task.schema import TaskDeadline, TaskFilters
from app.task.service import TaskService
from app.user.models import TenantRole


def test_excel_export_includes_applied_filters_and_pagination():
    service = TaskService(None, None, None)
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
    service = TaskService(None, None, None)
    service.list_tasks = AsyncMock(return_value=SimpleNamespace(items=[]))
    content = asyncio.run(
        service.export_tasks(
            SimpleNamespace(role=TenantRole.CLIENT), TaskFilters(), None, "csv"
        )
    ).decode("utf-8-sig")
    assert len(content.splitlines()) == 1
    assert "Фильтр" not in content
    assert "Неудачная оценка" not in content


def test_excel_id_selection_marks_other_filters_as_unused():
    service = TaskService(None, None, None)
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
        assert "Не применяется при выборе по ID задач" in sheet
        assert "ignored" not in sheet
