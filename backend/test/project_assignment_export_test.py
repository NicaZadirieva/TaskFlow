import csv
from io import BytesIO, StringIO
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

import pytest
from sqlalchemy.orm import Session

from app.project.routes import router
from app.task.models import TaskActivity
from test.task_executor_access_test import api  # noqa: F401


@pytest.mark.parametrize("format", ["csv", "excel"])
def test_export_retains_assignment_cycles_and_historical_roles(api, format):  # noqa: F811
    client, actor, engine = api
    client.app.include_router(router)
    actor["id"] = 1
    with Session(engine) as session:
        for task_id, tenant_id, kind, role, reason in [
            (1, 1, "assigned", "developer", ""),
            (1, 1, "removed", "developer", "=private reason"),
            (1, 1, "reassigned", "reviewer", "Возврат"),
            (1, 1, "removed", "reviewer", "Завершено"),
            (3, 1, "assigned", "other-project", ""),
            (4, 2, "assigned", "foreign", ""),
        ]:
            session.add(
                TaskActivity(
                    task_id=task_id,
                    tenant_id=tenant_id,
                    actor_id=1,
                    kind=kind,
                    details={"user_id": 4, "role": role, "reason": reason},
                )
            )
        session.commit()
    response = client.get(f"/v1/project/1/assignment-history/export?format={format}")
    assert response.status_code == 200
    if format == "csv":
        rows = list(
            csv.reader(StringIO(response.content.decode("utf-8-sig")), delimiter=";")
        )
        assert rows[2][8] == "'=private reason"
    else:
        with ZipFile(BytesIO(response.content)) as archive:
            sheet = fromstring(archive.read("xl/worksheets/sheet1.xml"))
            ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            rows = [
                [
                    (
                        cell.findtext("s:is/s:t", namespaces=ns)
                        or cell.findtext("s:v", namespaces=ns)
                        or ""
                    )
                    for cell in row.findall("s:c", ns)
                ]
                for row in sheet.findall("s:sheetData/s:row", ns)
            ]
            assert sheet.find("s:autoFilter", ns).attrib["ref"] == "A1:J5"
            assert sheet.findall("s:sheetData/s:row", ns)[1].findall("s:c", ns)[
                6
            ].attrib == {"s": "1"}
            assert float(rows[1][6]) > 40000
            assert sheet.findall(".//s:f", ns) == []
            assert rows[2][8] == "=private reason"
    assert len(rows) == 5
    assert [row[4] for row in rows[1:]] == [
        "developer",
        "developer",
        "reviewer",
        "reviewer",
    ]
    assert rows[3][9] == "Возврат"
    assert rows[4][8] == "Завершено"
    assert {row[0] for row in rows[1:]} == {"1"}


@pytest.mark.parametrize(
    "actor_id,project_id,status", [(1, 3, 404), (2, 2, 404), (4, 3, 404)]
)
def test_export_rejects_inaccessible_projects(api, actor_id, project_id, status):  # noqa: F811
    client, actor, _ = api
    client.app.include_router(router)
    actor["id"] = actor_id
    assert (
        client.get(f"/v1/project/{project_id}/assignment-history/export").status_code
        == status
    )
