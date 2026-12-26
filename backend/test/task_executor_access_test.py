import csv
from asyncio import run
from contextlib import asynccontextmanager
from io import BytesIO, StringIO
from unittest.mock import AsyncMock, Mock
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.executor.models import Executor
from app.executor.repository import ExecutorRepository, QualificationRepository
from app.executor.routes import router as executor_router
from app.executor.schema import CreateExecutorRequest
from app.executor.service import ExecutorService
from app.github_label.models import GithubLabel, task_github_label
from app.github_label.repository import GithubLabelRepo
from app.project.models import Project
from app.project.repository import ProjectRepository
from app.project.routes import router as project_router
from app.shared.db import Base, get_session
from app.task.models import Status, Task, TaskActivity
from app.task.repository import TaskRepository
from app.task.routes import router as task_router
from app.task.schema import CreateTaskRequest
from app.task.service import TaskService
from app.tenant.models import Tenant
from app.user.current_user import get_current_user
from app.user.models import TenantRole, User, UserQualification
from app.user.repository import UserRepository


@compiles(JSONB, "sqlite")
def compile_jsonb_for_sqlite(element, compiler, **kwargs):
    return "JSON"


def test_change_task_project_access_and_persistence(api):
    client, actor, _ = api
    actor["id"] = 4
    assert client.patch("/v1/task/1/project", json={"project_id": 2}).status_code == 403
    actor["id"] = 1
    assert client.patch("/v1/task/4/project", json={"project_id": 2}).status_code == 404
    assert client.patch("/v1/task/1/project", json={"project_id": 3}).status_code == 404
    assert client.patch("/v1/task/1/project", json={"project_id": 2}).status_code == 204
    assert client.get("/v1/task/1").json()["project_id"] == 2
    assert (
        client.patch("/v1/task/1/project", json={"project_id": None}).status_code == 204
    )
    assert client.get("/v1/task/1").json()["project_id"] is None


@pytest.mark.parametrize(("actor_id", "count"), [(1, 5), (2, 2), (4, 1), (6, 1)])
def test_statistics_scope_and_no_executor_double_count(api, actor_id, count):
    from datetime import UTC, datetime, timedelta

    from app.task.models import Priority

    client, actor, engine = api
    with Session(engine) as session:
        for task in session.scalars(select(Task)):
            task.priority = Priority.CRITICAL
            task.due_date = datetime.now(UTC) - timedelta(days=1)
            task.estimated_hours = 10
            task.estimated_budget = 100
        for executor in session.scalars(select(Executor)):
            executor.hourly_rate = 50
        session.commit()
    actor["id"] = actor_id
    response = client.get("/v1/task/statistics")
    assert response.status_code == 200
    data = response.json()
    assert data["urgent_tasks"] == count
    assert data["overdue_tasks"] == count
    assert len(data["urgent_task_ids"]) == len(data["overdue_task_ids"]) == count
    response = client.get(
        "/v1/task/all",
        params={
            "ids": ",".join(map(str, data["urgent_task_ids"] + [4])),
            "priority": "low",
            "status": "DONE",
            "q": "does not exist",
            "user_ids": "999999",
        },
    )
    assert response.status_code == 200
    assert {item["id"] for item in response.json()["items"]} == set(
        data["urgent_task_ids"]
    )
    assert client.get("/v1/task/all?ids=0").json()["items"] == []
    assert float(data["estimated_hours"]) == count * 10
    assert float(data["estimated_budget"]) == count * 100
    expected_hours = {1: 4, 2: 3, 4: 2, 6: 1}[actor_id]
    assert float(data["actual_hours"]) == expected_hours
    assert float(data["actual_budget"]) == expected_hours * 50


def test_statistics_excludes_done_counts_and_handles_empty_scope(api):
    from datetime import UTC, datetime, timedelta

    from app.task.models import Priority

    client, actor, engine = api
    with Session(engine) as session:
        task = session.get(Task, 1)
        task.priority = Priority.HIGH
        task.status = Status.DONE
        task.due_date = datetime.now(UTC) - timedelta(days=1)
        task.estimated_hours = 10
        session.commit()
    actor["id"] = 4
    data = client.get("/v1/task/statistics").json()
    assert data["urgent_tasks"] == data["overdue_tasks"] == 0
    assert float(data["estimated_hours"]) == 10
    actor["id"] = 5
    with Session(engine) as session:
        session.query(Executor).filter(Executor.user_id == 5).delete()
        session.commit()
    data = client.get("/v1/task/statistics").json()
    assert data["urgent_task_ids"] == data["overdue_task_ids"] == []
    assert all(
        float(value) == 0
        for key, value in data.items()
        if not key.endswith("_ids") and key not in {"overtime", "overtime_rule"}
    )


@pytest.mark.parametrize("actor_id", [1, 4])
@pytest.mark.parametrize("initial_status", list(Status))
@pytest.mark.parametrize("status", ["OPEN", "IN_PROGRESS", "DONE", "BACKLOG"])
def test_owner_and_assignee_change_task_status(api, actor_id, initial_status, status):
    client, actor, engine = api
    with Session(engine) as session:
        session.get(Task, 1).status = initial_status
        session.commit()
    actor["id"] = actor_id
    original = client.get("/v1/task/1").json()
    payload = {"version": original["version"], "status": status}
    response = client.patch("/v1/task/1/status", json=payload)
    assert response.status_code == 200
    changed = initial_status.value != status
    assert response.json()["version"] == original["version"] + int(changed)
    updated = client.get("/v1/task/1").json()
    assert updated["status"] == status
    assert updated["title"] == original["title"]
    assert client.patch("/v1/task/1/status", json=payload).status_code == (409 if changed else 200)
    with Session(engine) as session:
        activity = session.scalar(select(TaskActivity).where(TaskActivity.task_id == 1))
        if changed:
            assert activity.actor_id == actor_id
            assert activity.details == {"from": initial_status.value, "to": status}
        else:
            assert activity is None


@pytest.mark.parametrize(("active", "removed"), [(True, True), (False, False), (True, False)])
def test_task_creator_needs_active_assignment_to_change_status(api, active, removed):
    client, actor, engine = api
    with Session(engine) as session:
        session.get(Task, 1).created_by = 4
        executor = session.scalar(select(Executor).where(Executor.task_id == 1, Executor.user_id == 4))
        executor.is_active = active
        executor.removed = removed
        session.commit()
    actor["id"] = 4
    original = client.get("/v1/task/1").json()
    response = client.patch("/v1/task/1/status", json={"version": original["version"], "status": "DONE"})
    assert response.status_code == (200 if active and not removed else 403)


@pytest.mark.parametrize(("actor_id", "task_id", "expected"), [(2, 1, 403), (4, 2, 404), (1, 4, 404)])
def test_status_change_preserves_role_assignment_and_tenant_access(api, actor_id, task_id, expected):
    client, actor, _ = api
    actor["id"] = actor_id
    response = client.patch(
        f"/v1/task/{task_id}/status", json={"version": 1, "status": "DONE"}
    )
    assert response.status_code == expected


def test_update_task_fields_authorization_and_conflict(api):
    client, actor, _ = api
    actor["id"] = 1
    original = client.get("/v1/task/1").json()
    payload = {
        "version": original["version"],
        "title": "Updated",
        "description": "Details",
        "status": "IN_PROGRESS",
        "priority": "high",
        "due_date": None,
        "estimated_budget": "100.00",
        "actual_budget": None,
        "estimated_hours": "3.50",
        "actual_hours": "0.00",
        "note": None,
        "task_images": [],
        "tags": [{"name": "new tag"}],
    }
    actor["id"] = 4
    assert client.put("/v1/task/1", json=payload).status_code == 403
    actor["id"] = 1
    assert client.put("/v1/task/4", json=payload).status_code == 404
    response = client.put("/v1/task/1", json=payload)
    assert response.status_code == 200
    updated = client.get("/v1/task/1").json()
    assert updated["title"] == "Updated"
    assert updated["project_id"] == 1
    assert updated["estimated_hours"] == "3.50"
    assert [tag["name"] for tag in updated["tags"]] == ["new tag"]
    assert updated["version"] == original["version"] + 1
    assert client.put("/v1/task/1", json=payload).status_code == 409


def async_session_adapter(session):
    adapter = Mock(wraps=session)
    for method in (
        "execute",
        "scalar",
        "scalars",
        "get",
        "flush",
        "commit",
        "refresh",
        "rollback",
    ):
        setattr(adapter, method, AsyncMock(wraps=getattr(session, method)))

    @asynccontextmanager
    async def begin_nested():
        with session.begin_nested():
            yield

    adapter.begin_nested = begin_nested
    return adapter


@pytest.mark.parametrize(("actor_id", "expected"), [(1, [1, 2, 3, 6]), (2, [1, 2]), (4, [1]), (6, [4])])
def test_deadline_warnings_scope(api, actor_id, expected):
    from datetime import UTC, datetime, timedelta

    client, actor, engine = api
    deadline = datetime(2026, 12, 1, 12, tzinfo=UTC).replace(tzinfo=None)
    with Session(engine) as session:
        for project in session.scalars(select(Project)):
            project.deadline = deadline
        for task in session.scalars(select(Task)):
            task.due_date = deadline + timedelta(seconds=1)
        session.commit()
    actor["id"] = actor_id
    response = client.get("/v1/task/deadline-warnings")
    assert response.status_code == 200
    assert sorted(item["task_id"] for item in response.json()) == expected
    assert all(item["project_name"] and item["title"] for item in response.json())


def test_deadline_warnings_boundaries_and_refresh(api):
    from datetime import UTC, datetime, timedelta

    client, _, engine = api
    deadline = datetime(2026, 12, 1, 12, tzinfo=UTC).replace(tzinfo=None)
    with Session(engine) as session:
        session.get(Project, 1).deadline = deadline
        session.get(Task, 1).due_date = deadline
        session.get(Task, 2).due_date = deadline - timedelta(seconds=1)
        session.get(Task, 3).due_date = deadline + timedelta(days=1)
        session.commit()
    assert client.get("/v1/task/deadline-warnings").json() == []
    with Session(engine) as session:
        session.get(Task, 1).due_date = deadline + timedelta(seconds=1)
        session.commit()
    assert [item["task_id"] for item in client.get("/v1/task/deadline-warnings").json()] == [1]
    with Session(engine) as session:
        session.get(Project, 1).deadline = deadline + timedelta(days=1)
        session.commit()
    assert client.get("/v1/task/deadline-warnings").json() == []
    with Session(engine) as session:
        session.get(User, 1).is_active = False
        session.commit()
    assert client.get("/v1/task/deadline-warnings").status_code == 403


@pytest.mark.parametrize(("actor_id", "expected"), [(1, [1, 2, 3, 5, 6]), (2, [1, 2]), (4, [1]), (6, [4])])
def test_planned_hours_warnings_scope_and_correction(api, actor_id, expected):
    from datetime import UTC, datetime, timedelta

    client, actor, engine = api
    with Session(engine) as session:
        for task in session.scalars(select(Task)):
            task.due_date = datetime.now(UTC) + timedelta(hours=1)
            task.estimated_hours = 10
        session.commit()
    actor["id"] = actor_id
    response = client.get("/v1/task/deadline-warnings")
    assert response.status_code == 200
    data = response.json()
    assert sorted(item["task_id"] for item in data) == expected
    assert all(item["kind"] == "planned_hours" for item in data)
    with Session(engine) as session:
        for task in session.scalars(select(Task)):
            task.estimated_hours = 0.5
        session.commit()
    assert client.get("/v1/task/deadline-warnings").json() == []


def test_planned_hours_warnings_use_actual_hours_and_ignore_done(api):
    from datetime import UTC, datetime, timedelta

    client, _, engine = api
    with Session(engine) as session:
        task = session.get(Task, 1)
        task.due_date = datetime.now(UTC) + timedelta(minutes=30)
        task.estimated_hours = 3
        session.commit()
    data = client.get("/v1/task/deadline-warnings").json()
    assert len(data) == 1
    assert float(data[0]["remaining_hours"]) == 1
    with Session(engine) as session:
        session.get(Task, 1).status = Status.DONE
        session.commit()
    assert client.get("/v1/task/deadline-warnings").json() == []


def test_existing_assignment_inherits_profile_and_accepts_schedule_without_reassignment(api):
    client, _, engine = api
    before = client.get("/v1/task/1").json()["executors"]
    specialist = next(item for item in before if item["user_id"] == 4)
    assert specialist["effective_work_schedule"]["start"] == "09:00:00"
    with Session(engine) as session:
        session.get(User, 4).work_schedule = {"strategy": "daily_norm", "daily_hours": "6"}
        session.commit()
    inherited = next(item for item in client.get("/v1/task/1").json()["executors"] if item["user_id"] == 4)
    assert inherited["effective_work_schedule"]["daily_hours"] == "6"
    assert client.put("/v1/executor/work-schedule", json={"task_id": 1, "user_id": 4,
        "work_schedule": {"strategy": "interval", "start": "11:00", "end": "19:00"}}).status_code == 204
    after = client.get("/v1/task/1").json()["executors"]
    updated = next(item for item in after if item["user_id"] == 4)
    assert updated["id"] == specialist["id"]
    assert updated["hours"] == specialist["hours"]
    assert updated["effective_work_schedule"]["start"] == "11:00:00"
    assert len(after) == len(before)


def test_overtime_local_schedule_cost_access_and_current_participants(api):
    client, actor, engine = api
    with Session(engine) as session:
        assignment = session.scalar(select(Executor).where(Executor.task_id == 1, Executor.user_id == 4))
        assignment_id = assignment.id
        assignment.hourly_rate = 1500
        session.get(User, 4).work_schedule = {"strategy": "interval", "start": "10:00", "end": "17:00", "daily_hours": "8"}
        session.commit()
    assignee = next(item for item in client.get("/v1/task/1").json()["executors"] if item["user_id"] == 4)
    assert assignee["effective_work_schedule"]["start"] == "10:00:00"
    payload = {"id": assignment_id, "task_id": 1, "user_id": 4, "today_hours_to_add": 2,
               "local_started_at": "2026-11-30T17:00:00"}
    assert client.put("/v1/executor/hours/add", json=payload).status_code == 200
    result = client.get("/v1/task/statistics?project_id=1").json()["overtime"]
    assert (result["assignments"], result["participants"], float(result["indicator"])) == (1, 2, 0.5)
    member = next(item for item in result["members"] if item["user_id"] == 4)
    assert float(member["hours"]) == 2
    assert float(member["cost"]) == 3000
    assert member["task_ids"] == [1]
    assert client.get("/v1/task/1").json()["estimation_failed"] is True
    warnings = client.get("/v1/task/overtime-warnings").json()
    assert len(warnings) == 1
    assert warnings[0]["task_ids"] == [1]
    assert float(warnings[0]["cost"]) == 3000
    events = client.get("/v1/task/1/activity").json()
    assert any(event["kind"] == "estimation_failed" and event["details"].get("reason") == "Переработка" for event in events)
    actor["id"] = 2
    assert client.get("/v1/task/overtime-warnings").json() == []
    assert client.get("/v1/task/statistics?project_id=1").json()["overtime"] is None
    assert client.put("/v1/executor/work-schedule", json={"task_id": 1, "user_id": 4}).status_code == 403
    actor["id"] = 6
    assert client.get("/v1/task/overtime-warnings").json() == []
    assert client.put("/v1/executor/work-schedule", json={"task_id": 1, "user_id": 4}).status_code == 404
    assert client.get("/v1/task/statistics?project_id=1").json()["overtime"]["participants"] == 0
    actor["id"] = 1
    assert client.put("/v1/executor/work-schedule", json={"task_id": 1, "user_id": 4,
        "work_schedule": {"strategy": "daily_norm", "daily_hours": "4"}}).status_code == 204
    # Changing the policy does not rewrite previously recorded interval overtime.
    assert float(client.get("/v1/task/statistics?project_id=1").json()["overtime"]["members"][0]["cost"]) == 3000
    assert client.put("/v1/executor/hours/add", json={**payload, "local_started_at": "2026-11-30T17:00:00+03:00"}).status_code == 422
    assert client.post("/v1/executor/remove", json={"task_id": 1, "user_id": 4}).status_code == 200
    result = client.get("/v1/task/statistics?project_id=1").json()["overtime"]
    assert (result["assignments"], result["participants"]) == (0, 1)


@pytest.fixture
def api():
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        session.add_all(
            [Tenant(name="One", slug="one"), Tenant(name="Two", slug="two")]
        )
        for user_id, tenant_id, role in [
            (1, 1, TenantRole.OWNER),
            (2, 1, TenantRole.CLIENT),
            (3, 1, TenantRole.CLIENT),
            (4, 1, TenantRole.TEAM),
            (5, 1, TenantRole.TEAM),
            (6, 2, TenantRole.OWNER),
        ]:
            user = User(
                login=f"user{user_id}",
                tenant_id=tenant_id,
                role=role,
                name=f"User {user_id}",
                email=f"user{user_id}@example.com",
                password_hash="unused",
            )
            user.id = user_id
            session.add(user)
        session.add_all(
            [
                UserQualification(user_id=1, role="Backend", level=1, position=0),
                UserQualification(user_id=4, role="executor", level=1, position=0),
                UserQualification(user_id=5, role="executor", level=1, position=0),
                UserQualification(user_id=5, role="Backend", level=1, position=1),
                UserQualification(user_id=5, role="Frontend", level=1, position=2),
            ]
        )
        session.add_all(
            [
                Project(id=1, tenant_id=1, client_id=2, name="Client 2"),
                Project(id=2, tenant_id=1, client_id=3, name="Client 3"),
                Project(id=3, tenant_id=2, name="Other tenant"),
                Project(id=4, tenant_id=1, name="Unlinked project"),
            ]
        )
        for task_id, project_id, tenant_id in [
            (1, 1, 1),
            (2, 1, 1),
            (3, 2, 1),
            (4, 3, 2),
            (5, None, 1),
            (6, 4, 1),
            (7, 3, 1),
        ]:
            task = Task(
                tenant_id=tenant_id,
                created_by=1 if tenant_id == 1 else 6,
                title=f"Task {task_id}",
                status=Status.OPEN,
                project_id=project_id,
                executors=[],
            )
            task.id = task_id
            task.tags = [GithubLabel(tenant_id=tenant_id, name=f"tag{task_id}")]
            session.add(task)
        for task_id, user_id, tenant_id, active, removed in [
            (1, 4, 1, True, False),
            (1, 5, 1, True, False),
            (2, 4, 1, True, True),
            (3, 4, 1, False, False),
            (4, 6, 2, True, False),
            (7, 4, 1, True, False),
        ]:
            session.add(
                Executor(
                    user_id=user_id,
                    task_id=task_id,
                    tenant_id=tenant_id,
                    role_in_task="executor",
                    is_active=active,
                    removed=removed,
                    hours=1,
                )
            )
        session.commit()

    app = FastAPI()
    app.include_router(task_router)
    app.include_router(executor_router)
    actor = {"id": 1}

    async def database():
        with Session(engine, expire_on_commit=False) as session:
            yield async_session_adapter(session)

    async def current_user():
        with Session(engine) as session:
            return session.get(User, actor["id"])

    app.dependency_overrides[get_session] = database
    app.dependency_overrides[get_current_user] = current_user
    with TestClient(app) as client:
        yield client, actor, engine
    engine.dispose()


@pytest.mark.parametrize(
    ("project_id", "assignee_ids", "error"),
    [
        (3, [5], "Project not found"),
        (1, [5, 6], "Assignee not found"),
        (1, [5], None),
    ],
)
def test_create_task_service_validates_tenant_before_writing(
    api, project_id, assignee_ids, error
):
    _, _, engine = api
    dto = CreateTaskRequest(
        title="New task",
        project_id=project_id,
        executors=[
            {
                "user_id": user_id,
                "login": f"user{user_id}",
                "role_in_task": "executor",
                "is_active": True,
                "hours": 0,
                "planned": 1,
                "hourly_rate": 1,
            }
            for user_id in assignee_ids
        ],
    )
    with Session(engine, expire_on_commit=False) as session:
        adapter = async_session_adapter(session)
        service = TaskService(
            TaskRepository(adapter),
            QualificationRepository(adapter),
            GithubLabelRepo(adapter),
            ProjectRepository(adapter),
        )
        task_count = session.scalar(select(func.count()).select_from(Task))
        executor_count = session.scalar(select(func.count()).select_from(Executor))
        if error:
            with pytest.raises(HTTPException) as exc:
                run(service.create_task(tenant_id=1, user_id=1, dto=dto))
            assert (exc.value.status_code, exc.value.detail) == (404, error)
            assert session.scalar(select(func.count()).select_from(Task)) == task_count
            assert (
                session.scalar(select(func.count()).select_from(Executor))
                == executor_count
            )
            return
        task_id = run(service.create_task(tenant_id=1, user_id=1, dto=dto)).id

    with Session(engine) as session:
        task = session.get(Task, task_id)
        assert (task.tenant_id, task.project_id) == (1, project_id)
        assert [(e.tenant_id, e.user_id) for e in task.executors] == [(1, 5)]


@pytest.mark.parametrize(
    ("task_id", "login", "error"),
    [
        (4, "user5", "Task not found"),
        (2, "user6", "Assignee not found"),
        (2, "user5", None),
    ],
)
def test_create_executor_service_validates_tenant_before_writing(
    api, task_id, login, error
):
    _, _, engine = api
    dto = CreateExecutorRequest(task_id=task_id, login=login, role_in_task="executor")
    with Session(engine, expire_on_commit=False) as session:
        adapter = async_session_adapter(session)
        service = ExecutorService(
            ExecutorRepository(adapter),
            QualificationRepository(adapter),
            UserRepository(adapter),
            ProjectRepository(adapter),
        )
        executor_count = session.scalar(select(func.count()).select_from(Executor))
        if error:
            with pytest.raises(HTTPException) as exc:
                run(service.create_executor(tenant_id=1, user_id=1, dto=dto))
            assert (exc.value.status_code, exc.value.detail) == (404, error)
            assert (
                session.scalar(select(func.count()).select_from(Executor))
                == executor_count
            )
            return
        executor, _ = run(service.create_executor(tenant_id=1, user_id=1, dto=dto))
        executor_id = executor.id

    with Session(engine) as session:
        executor = session.get(Executor, executor_id)
        assert (executor.tenant_id, executor.task_id, executor.user_id) == (
            1,
            task_id,
            5,
        )


@pytest.mark.parametrize(
    ("actor_id", "expected"),
    [
        (1, {1, 2, 3, 5, 6}),
        (2, {1, 2}),
        (3, {3}),
        (4, {1}),
        (6, {4}),
    ],
)
def test_task_list_and_count_share_the_same_scope(api, actor_id, expected):
    client, actor, _ = api
    actor["id"] = actor_id
    response = client.get("/v1/task/all")
    assert response.status_code == 200, response.json()
    assert {item["id"] for item in response.json()["items"]} == expected
    assert client.get("/v1/task/all?limit=1").json()["total"] == len(expected)


@pytest.mark.parametrize(("actor_id", "visible"), [(2, False), (1, True), (4, True)])
def test_backlog_visibility_is_enforced_across_api_reads(api, actor_id, visible):
    client, actor, engine = api
    client.app.include_router(project_router)
    with Session(engine) as session:
        session.get(Task, 1).status = Status.BACKLOG
        session.commit()
    actor["id"] = actor_id

    response = client.get("/v1/task/1")
    assert response.status_code == (200 if visible else 404)
    tasks = client.get("/v1/task/all").json()
    assert (1 in {task["id"] for task in tasks["items"]}) == visible
    expected_total = {1: 5, 2: 1, 4: 1}[actor_id]
    assert client.get("/v1/task/all?limit=1").json()["total"] == expected_total
    backlog = client.get("/v1/task/all?status=BACKLOG").json()
    assert {task["id"] for task in backlog["items"]} == ({1} if visible else set())
    assert backlog["total"] == int(visible)
    my_tasks = client.get("/v1/task/my").json()
    assert (1 in {task["id"] for task in my_tasks["items"]}) == (actor_id == 4)
    tags = client.get("/v1/task/filters/tags").json()
    assert ("tag1" in {tag["name"] for tag in tags}) == visible
    assignees = client.get("/v1/task/filters/assignees").json()
    assert (5 in {user["user_id"] for user in assignees}) == visible
    executors = client.get("/v1/executor/executors?only_active=false").json()
    assert (1 in {item["task_id"] for item in executors["items"]}) == visible
    project = client.get("/v1/project/1").json()
    assert (1 in {task["id"] for task in project["tasks"]}) == visible
    projects = client.get("/v1/project").json()
    project = next(project for project in projects if project["id"] == 1)
    assert (1 in {task["id"] for task in project["tasks"]}) == visible


@pytest.mark.parametrize("status", ["OPEN", "IN_PROGRESS", "DONE", "BACKLOG"])
@pytest.mark.parametrize("project_id", [None, 1, 2, 3])
def test_client_cannot_create_tasks_in_any_status_or_project(api, status, project_id):
    client, actor, engine = api
    actor["id"] = 2
    with Session(engine) as session:
        before = session.scalar(select(func.count()).select_from(Task))
    response = client.post(
        "/v1/task/create",
        json={"title": "Forbidden", "project_id": project_id, "status": status},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Task creation is forbidden"
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Task)) == before


def test_team_cannot_expand_scope_with_assignee_filters(api):
    client, actor, _ = api
    actor["id"] = 4
    assert client.get("/v1/task/all?user_ids=6").json()["total"] == 0
    assert client.get("/v1/task/my").json()["total"] == 1
    assignees = client.get("/v1/task/filters/assignees").json()
    assert {assignee["user_id"] for assignee in assignees} == {4, 5}
    assert {tag["name"] for tag in client.get("/v1/task/filters/tags").json()} == {
        "tag1"
    }
    response = client.get("/v1/executor/executors?only_active=false")
    assert response.status_code == 200, response.json()
    assert {item["task_id"] for item in response.json()["items"]} == {1}


@pytest.mark.parametrize(
    ("actor_id", "project_id", "status"),
    [
        (1, None, 201),
        (1, 3, 404),
        (2, 1, 403),
        (4, 1, 201),
        (4, 2, 403),
        (4, None, 403),
    ],
)
def test_create_task_requires_project_access(api, actor_id, project_id, status):
    client, actor, _ = api
    actor["id"] = actor_id
    response = client.post(
        "/v1/task/create", json={"title": "New", "project_id": project_id}
    )
    assert response.status_code == status, response.json()


@pytest.mark.parametrize("status", ["OPEN", "IN_PROGRESS", "DONE", "BACKLOG"])
@pytest.mark.parametrize("assignment", ["none", "other", "removed", "inactive"])
def test_team_sees_created_project_tasks_regardless_of_executors(
    api, status, assignment
):
    client, actor, engine = api
    client.app.include_router(project_router)
    actor["id"] = 4
    response = client.post(
        "/v1/task/create",
        json={"title": "Created by TEAM", "project_id": 1, "status": status},
    )
    assert response.status_code == 201, response.json()
    task_id = response.json()["id"]
    with Session(engine) as session:
        assert session.get(Task, task_id).created_by == 4
        assert session.get(Task, task_id).executors == []
        if assignment != "none":
            session.add(
                Executor(
                    user_id=5 if assignment == "other" else 4,
                    task_id=task_id,
                    tenant_id=1,
                    role_in_task="executor",
                    is_active=assignment != "inactive",
                    removed=assignment == "removed",
                )
            )
        session.commit()

    assert client.get(f"/v1/task/{task_id}").status_code == 200
    tasks = client.get("/v1/task/all").json()
    assert {task["id"] for task in tasks["items"]} == {1, task_id}
    assert tasks["total"] == 2
    assert client.get("/v1/task/all?limit=1").json()["total"] == 2
    project = client.get("/v1/project/1").json()
    assert {task["id"] for task in project["tasks"]} == {1, task_id}
    actor["id"] = 5
    assert client.get(f"/v1/task/{task_id}").status_code == (
        200 if assignment == "other" else 404
    )


def test_team_authorship_does_not_grant_project_assignment(api):
    client, actor, engine = api
    with Session(engine) as session:
        session.get(Task, 3).created_by = 4
        session.commit()
    actor["id"] = 4
    assert client.get("/v1/task/3").status_code == 200
    response = client.post(
        "/v1/task/create", json={"title": "Forbidden", "project_id": 2}
    )
    assert response.status_code == 403


@pytest.mark.parametrize("task_id", [4, 5, 7])
def test_team_authorship_preserves_tenant_and_project_boundaries(api, task_id):
    client, actor, engine = api
    with Session(engine) as session:
        session.get(Task, task_id).created_by = 4
        session.commit()
    actor["id"] = 4
    assert client.get(f"/v1/task/{task_id}").status_code == 404
    tasks = client.get("/v1/task/all").json()
    assert {task["id"] for task in tasks["items"]} == {1}
    assert tasks["total"] == 1


@pytest.mark.parametrize(
    ("actor_id", "target", "status"),
    [
        (4, 4, 403),
        (1, 2, 404),
        (1, 6, 404),
        (1, 5, 201),
    ],
)
def test_inline_assignments_require_owner_and_same_tenant_assignee(
    api, actor_id, target, status
):
    client, actor, _ = api
    actor["id"] = actor_id
    response = client.post(
        "/v1/task/create",
        json={
            "title": "New",
            "project_id": 1,
            "executors": [
                {
                    "user_id": target,
                    "login": f"user{target}",
                    "role_in_task": "executor",
                    "is_active": True,
                    "hours": 0,
                    "planned": 1,
                    "hourly_rate": 1,
                }
            ],
        },
    )
    assert response.status_code == status, response.json()
    if status != 201:
        actor["id"] = 1
        assert client.get("/v1/task/all").json()["total"] == 5


@pytest.mark.parametrize(
    ("method", "path", "fields"),
    [
        ("POST", "create", {"login": "user4", "role_in_task": "executor"}),
        ("POST", "remove", {"user_id": 4}),
        ("POST", "reassign", {"user_id": 4}),
        ("PUT", "admin/hours/change", {"user_id": 4, "id": 1, "hours": 8}),
    ],
)
@pytest.mark.parametrize(
    ("actor_id", "task_id", "status"),
    [
        (2, 1, 403),
        (4, 1, 403),
        (1, 4, 404),
        (1, 7, 404),
    ],
)
def test_assignment_and_admin_hours_require_owner_of_task_tenant(
    api,
    method,
    path,
    fields,
    actor_id,
    task_id,
    status,
):
    client, actor, _ = api
    actor["id"] = actor_id
    response = client.request(
        method, f"/v1/executor/{path}", json={"task_id": task_id, **fields}
    )
    assert response.status_code == status, response.json()


@pytest.mark.parametrize(
    ("actor_id", "task_id", "user_id", "assignment_id", "status"),
    [
        (2, 1, 2, 1, 403),
        (4, 1, 5, 2, 403),
        (4, 2, 4, 3, 404),
        (4, 3, 4, 4, 404),
        (4, 1, 4, 2, 404),
        (4, 1, 4, 1, 200),
        (1, 1, 5, 2, 200),
        (1, 4, 6, 5, 404),
    ],
)
def test_add_hours_requires_active_assignment_and_permission(
    api,
    actor_id,
    task_id,
    user_id,
    assignment_id,
    status,
):
    client, actor, engine = api
    actor["id"] = actor_id
    response = client.put(
        "/v1/executor/hours/add",
        json={
            "id": assignment_id,
            "task_id": task_id,
            "user_id": user_id,
            "today_hours_to_add": 2,
            "comment": "  Работа над задачей  ",
        },
    )
    assert response.status_code == status, response.json()
    with Session(engine) as session:
        assert session.get(Executor, assignment_id).hours == (3 if status == 200 else 1)
        comments = list(
            session.scalars(select(TaskActivity).where(TaskActivity.kind == "comment"))
        )
        if status == 200:
            assert len(comments) == 1
            assert comments[0].details == {"text": "Работа над задачей"}
            assert comments[0].actor_id == actor_id
            assert comments[0].tenant_id == 1
        else:
            assert comments == []


def test_owner_can_manage_assignments_in_own_tenant(api):
    client, _, _ = api
    payload = {"task_id": 2, "role_in_task": "executor"}
    assert (
        client.post(
            "/v1/executor/create",
            json={**payload, "login": "user6"},
        ).status_code
        == 404
    )
    response = client.post("/v1/executor/create", json={**payload, "login": "user5"})
    assert response.status_code == 201, response.json()
    assignment_id = response.json()["id"]

    payload = {"task_id": 2, "user_id": 5}
    response = client.put(
        "/v1/executor/admin/hours/change",
        json={**payload, "id": assignment_id, "hours": 3},
    )
    assert response.status_code == 200, response.json()
    assert float(response.json()["user_hours"]) == 3
    assert client.post("/v1/executor/remove", json=payload).status_code == 200
    assert client.post("/v1/executor/reassign", json=payload).status_code == 200


@pytest.mark.parametrize("failure", ["tag", "executor"])
def test_create_task_rolls_back_late_failure(api, monkeypatch, failure):
    client, _, engine = api
    original_attach = GithubLabelRepo.attach_or_create
    attached = []
    inserted = []

    async def attach(repo, task_id, tenant_id, name, **kwargs):
        if failure == "tag" and attached:
            raise HTTPException(422, "Second tag failed")
        label = await original_attach(repo, task_id, tenant_id, name, **kwargs)
        attached.append(label.id)
        return label

    def insert_executor(mapper, connection, target):
        inserted.append(target.user_id)
        if failure == "executor" and len(inserted) == 2:
            raise HTTPException(422, "Second executor failed")

    monkeypatch.setattr(GithubLabelRepo, "attach_or_create", attach)
    event.listen(Executor, "before_insert", insert_executor)
    tables = [Task, GithubLabel, Executor, task_github_label]
    with Session(engine) as session:
        before = [session.scalar(select(func.count()).select_from(t)) for t in tables]
    try:
        response = client.post(
            "/v1/task/create",
            json={
                "title": "Must be rolled back",
                "tags": [{"name": "new-tag1"}, {"name": "new-tag2"}],
                "executors": [
                    {
                        "user_id": user_id,
                        "login": f"user{user_id}",
                        "role_in_task": "executor",
                        "is_active": True,
                        "hours": 0,
                        "planned": 1,
                        "hourly_rate": 1,
                    }
                    for user_id in [4, 5]
                ],
            },
        )
        assert response.status_code == 422, response.text
        assert len(attached) == (1 if failure == "tag" else 2)
        if failure == "executor":
            assert inserted == [4, 5]
        with Session(engine) as session:
            after = [
                session.scalar(select(func.count()).select_from(t)) for t in tables
            ]
            assert after == before
    finally:
        event.remove(Executor, "before_insert", insert_executor)


@pytest.mark.parametrize(
    ("actor_id", "task_id", "status"),
    [
        (1, 1, 200),
        (1, 999, 404),
        (1, 4, 404),
        (1, 7, 404),
        (2, 1, 200),
        (2, 3, 404),
        (2, 5, 404),
        (4, 1, 200),
        (4, 2, 404),
        (4, 3, 404),
        (4, 7, 404),
        (6, 4, 200),
        (6, 1, 404),
    ],
)
def test_task_detail_access(api, actor_id, task_id, status):
    client, actor, _ = api
    actor["id"] = actor_id
    response = client.get(f"/v1/task/{task_id}")
    assert response.status_code == status
    if status == 200:
        body = response.json()
        assert body["id"] == task_id
        assert body["tags"]
        assert "executors_actual_hours" in body
        if task_id == 1:
            assert len(body["executors"]) == 2
            assert body["executors_actual_hours"] == "2.00"


def test_task_detail_inactive_user(api):
    client, _, engine = api
    with Session(engine) as session:
        session.get(User, 1).is_active = False
        session.commit()
    assert client.get("/v1/task/1").status_code == 403


@pytest.mark.parametrize("actor_id", [1])
def test_failed_estimation_persists_and_is_idempotent(api, actor_id):
    client, actor, _ = api
    actor["id"] = actor_id
    before = client.get("/v1/task/1").json()
    assert before["estimation_failed"] is False
    for _ in range(2):
        assert client.post("/v1/task/1/estimation-failed").status_code == 204
    after = client.get("/v1/task/1").json()
    assert after["estimation_failed"] is True
    assert after["version"] == before["version"] + 1
    history = client.get("/v1/task/1/activity").json()
    events = [event for event in history if event["kind"] == "estimation_failed"]
    assert len(events) == 1
    assert events[0]["actor_id"] == actor_id

    for _ in range(2):
        assert client.delete("/v1/task/1/estimation-failed").status_code == 204
    cleared = client.get("/v1/task/1").json()
    assert cleared["estimation_failed"] is False
    assert cleared["version"] == after["version"] + 1
    history = client.get("/v1/task/1/activity").json()
    cleared_events = [event for event in history if event["kind"] == "estimation_failed_cleared"]
    assert len(cleared_events) == 1
    assert cleared_events[0]["actor_id"] == actor_id
    assert client.post("/v1/task/1/estimation-failed").status_code == 204
    assert client.get("/v1/task/1").json()["estimation_failed"] is True


@pytest.mark.parametrize(
    "actor_id,task_id,status", [(2, 1, 403), (4, 1, 403), (1, 4, 404), (4, 4, 403), (6, 1, 403)]
)
def test_failed_estimation_rejects_forbidden_access(api, actor_id, task_id, status):
    client, actor, engine = api
    actor["id"] = actor_id
    assert client.post(f"/v1/task/{task_id}/estimation-failed").status_code == status
    assert client.delete(f"/v1/task/{task_id}/estimation-failed").status_code == status
    with Session(engine) as session:
        assert session.get(Task, task_id).estimation_failed is False


@pytest.mark.parametrize("actor_id", [1, 2, 4])
def test_failed_estimation_visibility_is_owner_only(api, actor_id):
    client, actor, _ = api
    assert client.post("/v1/task/1/estimation-failed").status_code == 204
    assert client.delete("/v1/task/1/estimation-failed").status_code == 204
    assert client.post("/v1/task/1/estimation-failed").status_code == 204
    actor["id"] = actor_id
    task = client.get("/v1/task/1").json()
    page = client.get("/v1/task/all").json()
    listed = next(item for item in page["items"] if item["id"] == 1)
    history = client.get("/v1/task/1/activity").json()
    kinds = {event["kind"] for event in history}
    if actor_id == 1:
        assert task["estimation_failed"] is True
        assert listed["estimation_failed"] is True
        assert {"estimation_failed", "estimation_failed_cleared"} <= kinds
    else:
        assert "estimation_failed" not in task
        assert "estimation_failed" not in listed
        assert not {"estimation_failed", "estimation_failed_cleared"} & kinds


@pytest.mark.parametrize("endpoint", ["all", "my"])
def test_task_search_pagination_and_scope(api, endpoint):
    client, actor, engine = api
    with Session(engine) as session:
        for task in session.scalars(select(Task)):
            task.title = "Other"
            task.description = None
        session.get(Task, 1).title = "Release checklist"
        session.get(Task, 2).description = "Prepare RELEASE notes"
        session.get(Task, 4).title = "Release in another tenant"
        for task_id in [1, 2]:
            session.add(
                Executor(
                    user_id=1,
                    task_id=task_id,
                    tenant_id=1,
                    role_in_task="executor",
                    is_active=True,
                    removed=False,
                )
            )
        session.commit()
    response = client.get(f"/v1/task/{endpoint}", params={"q": " release ", "limit": 1})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert len(data["items"]) == 1
    first_id = data["items"][0]["id"]
    second = client.get(
        f"/v1/task/{endpoint}", params={"q": "release", "limit": 1, "offset": 1}
    ).json()
    assert second["total"] == 2
    assert {first_id, second["items"][0]["id"]} == {1, 2}
    actor["id"] = 4
    scoped = client.get(f"/v1/task/{endpoint}", params={"q": "release"}).json()
    assert scoped["total"] == 1
    assert scoped["items"][0]["id"] == 1


@pytest.mark.parametrize("query", ["%", "_", "/"])
def test_task_search_treats_wildcards_literally(api, query):
    client, _, engine = api
    with Session(engine) as session:
        session.get(Task, 1).title = f"Literal {query} character"
        session.commit()
    data = client.get("/v1/task/all", params={"q": query}).json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == 1


def _export_rows(response, format):
    if format == "csv":
        assert response.content.startswith(b"\xef\xbb\xbf")
        return list(
            csv.reader(StringIO(response.content.decode("utf-8-sig")), delimiter=";")
        )
    with ZipFile(BytesIO(response.content)) as archive:
        for name in archive.namelist():
            fromstring(archive.read(name))
        sheet = fromstring(archive.read("xl/worksheets/sheet1.xml"))
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    assert sheet.findall(".//s:f", ns) == []
    return [
        [cell.text or "" for cell in row.findall("s:c/s:is/s:t", ns)]
        for row in sheet.findall("s:sheetData/s:row", ns)
    ]


@pytest.mark.parametrize("format", ["csv", "excel"])
@pytest.mark.parametrize("actor_id", [1, 2, 4, 6])
def test_export_preserves_list_scope_filters_sorting_and_page(api, format, actor_id):
    client, actor, _ = api
    actor["id"] = actor_id
    params = {"limit": 1, "offset": 0, "sort_by": "priority", "sort_order": "asc"}
    for extra in [
        {},
        {"offset": 1},
        {"q": "absent"},
        {"status": "OPEN"},
        {"user_ids": 4},
        {"tag_ids": 1},
        {"priority": "high"},
        {"deadline": "overdue"},
    ]:
        query = {**params, **extra}
        expected = client.get("/v1/task/all", params=query)
        assert expected.status_code == 200, expected.text
        response = client.get("/v1/task/export", params={**query, "format": format})
        assert response.status_code == 200, response.text
        rows = _export_rows(response, format)
        assert ("Неудачная оценка" in rows[0]) is (actor_id == 1)
        assert [int(row[0]) for row in rows[1:]] == [
            task["id"] for task in expected.json()["items"]
        ]
        assert response.headers["cache-control"] == "no-store"
        extension = "csv" if format == "csv" else "xlsx"
        assert (
            response.headers["content-disposition"]
            == f'attachment; filename="tasks.{extension}"'
        )


@pytest.mark.parametrize("format", ["csv", "excel"])
def test_export_estimation_flag_special_characters_and_formula_safety(api, format):
    client, _, engine = api
    with Session(engine) as session:
        task = session.get(Task, 1)
        task.title = '=HYPERLINK("url")'
        task.description = 'Кириллица; "кавычки"\n& <текст>'
        task.estimation_failed = True
        session.commit()
    response = client.get("/v1/task/export", params={"format": format})
    assert response.status_code == 200
    rows = _export_rows(response, format)
    task_row = next(row for row in rows[1:] if row[0] == "1")
    assert task_row[1] == ("'" if format == "csv" else "") + '=HYPERLINK("url")'
    assert task_row[2] == 'Кириллица; "кавычки"\n& <текст>'
    assert task_row[-1] == "Да"
    assert any(row[-1] == "Нет" for row in rows[1:])


def test_export_rejects_invalid_format_and_inactive_user(api):
    client, _, engine = api
    assert client.get("/v1/task/export?format=pdf").status_code == 422
    assert client.get("/v1/task/export?limit=501").status_code == 422
    with Session(engine) as session:
        session.get(User, 1).is_active = False
        session.commit()
    assert client.get("/v1/task/export").status_code == 403


@pytest.mark.parametrize("actor_id", [1, 2, 4, 6])
def test_statistics_filters_project_within_user_scope(api, actor_id):
    from app.task.models import Priority

    client, actor, engine = api
    with Session(engine) as session:
        for task in session.scalars(select(Task)):
            task.priority = Priority.CRITICAL
            task.estimated_budget = 100
            task.estimated_hours = 10
        session.commit()
    actor["id"] = actor_id
    all_ids = client.get("/v1/task/statistics").json()["urgent_task_ids"]
    with Session(engine) as session:
        expected = [task.id for task in session.scalars(select(Task))
                    if task.id in all_ids and task.project_id == 1]
    data = client.get("/v1/task/statistics?project_id=1").json()
    assert sorted(data["urgent_task_ids"]) == sorted(expected)
    assert data["urgent_tasks"] == len(expected)
    assert float(data["estimated_budget"]) == len(expected) * 100
    assert float(data["estimated_hours"]) == len(expected) * 10
    empty = client.get("/v1/task/statistics?project_id=999999").json()
    assert empty["urgent_task_ids"] == []
    assert float(empty["actual_budget"]) == 0
    assert client.get("/v1/task/statistics?project_id=0").status_code == 422
