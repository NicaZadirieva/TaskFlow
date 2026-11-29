import pytest
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.project.routes import router
from app.task.models import Status, Task
from app.user.models import User
from test.task_executor_access_test import api  # noqa: F401


def test_project_rates_are_scoped_and_recalculate_assignments(api):  # noqa: F811
    client, actor, engine = api
    client.app.include_router(router)
    with Session(engine) as session:
        session.get(User, 5).hourly_rate = 700
        session.commit()

    actor["id"] = 1
    rates = [{"user_id": 5, "role": "Backend", "hourly_rate": 1200}]
    assert client.put("/v1/project/1/rates", json=rates).status_code == 204
    assert client.put("/v1/project/3/rates", json=rates).status_code == 404
    assert (
        client.put("/v1/project/1/rates", json=[{**rates[0], "user_id": 6}]).status_code
        == 404
    )
    assert client.put("/v1/project/1/rates", json=rates * 2).status_code == 422
    actor["id"] = 4
    assert client.get("/v1/project/1/rates").status_code == 403
    actor["id"] = 1

    payload = {
        "task_id": 2,
        "login": "user5",
        "role_in_task": "Backend",
        "hours": 2,
        "planned": 3,
        "hourly_rate": 1,
    }
    assigned = client.post("/v1/executor/create", json=payload)
    assert assigned.status_code == 201
    assert assigned.json()["hourly_rate"] == 1200
    assert (
        client.put(
            "/v1/project/1/rates", json=[{**rates[0], "hourly_rate": 2000}]
        ).status_code
        == 204
    )
    task = client.get("/v1/task/2").json()
    assert task["executors_actual_budget"] == "4000.00"
    assert task["executors_estimated_budget"] == "6000.00"
    assert client.get("/v1/project/1").json()["preliminary_estimate"] == "6000.00"
    assert client.put("/v1/project/1/rates", json=[]).status_code == 204
    task = client.get("/v1/task/2").json()
    assert task["executors_estimated_budget"] == "2100.00"
    assert client.get("/v1/project/1").json()["preliminary_estimate"] == "2100.00"

    fallback = client.post(
        "/v1/executor/create",
        json={**payload, "task_id": 5, "role_in_task": "Frontend"},
    )
    assert fallback.status_code == 201
    assert fallback.json()["hourly_rate"] == 700


@pytest.mark.parametrize("status", [Status.IN_PROGRESS, Status.DONE])
@pytest.mark.parametrize("change", ["update", "delete", "role", "add"])
def test_started_project_protects_active_assignee_rates(api, status, change):  # noqa: F811
    client, _, engine = api
    client.app.include_router(router)
    rate = {"user_id": 5, "role": "Backend", "hourly_rate": 1200}
    assert client.put("/v1/project/1/rates", json=[rate]).status_code == 204
    with Session(engine) as session:
        session.get(Task, 2).status = status
        session.commit()

    original = client.get("/v1/project/1/rates").json()
    assert client.put("/v1/project/1/rates", json=[rate]).status_code == 204
    changes = {
        "update": [{**rate, "hourly_rate": 2000}],
        "delete": [],
        "role": [{**rate, "role": "Frontend"}],
        "add": [rate, {**rate, "role": "Frontend"}],
    }
    response = client.put("/v1/project/1/rates", json=changes[change])
    assert response.status_code == 409
    current = client.get("/v1/project/1/rates").json()
    assert [(r["user_id"], r["role"], r["hourly_rate"]) for r in current] == [
        (r["user_id"], r["role"], r["hourly_rate"]) for r in original
    ]


@pytest.mark.parametrize("status", [Status.OPEN, Status.BACKLOG])
def test_unstarted_project_allows_assignee_rate_changes(api, status):  # noqa: F811
    client, _, engine = api
    client.app.include_router(router)
    with Session(engine) as session:
        session.get(Task, 1).status = status
        session.get(Task, 2).status = status
        session.commit()
    rate = {"user_id": 5, "role": "Backend", "hourly_rate": 1200}
    assert client.put("/v1/project/1/rates", json=[rate]).status_code == 204
    rate["hourly_rate"] = 2000
    assert client.put("/v1/project/1/rates", json=[rate]).status_code == 204
    assert client.put("/v1/project/1/rates", json=[]).status_code == 204


@pytest.mark.parametrize("assignment", ["none", "inactive", "removed", "other_tenant"])
@pytest.mark.parametrize("status", [Status.IN_PROGRESS, Status.DONE])
def test_started_project_allows_rates_without_active_assignment(api, assignment, status):  # noqa: F811
    client, _, engine = api
    client.app.include_router(router)
    with Session(engine) as session:
        session.get(Task, 6).status = status
        if assignment != "none":
            session.add(
                Executor(
                    user_id=5,
                    task_id=6,
                    tenant_id=2 if assignment == "other_tenant" else 1,
                    role_in_task="Backend",
                    is_active=assignment != "inactive",
                    removed=assignment == "removed",
                )
            )
        session.commit()
    rate = {"user_id": 5, "role": "Backend", "hourly_rate": 1200}
    assert client.put("/v1/project/4/rates", json=[rate]).status_code == 204
    rate["hourly_rate"] = 2000
    assert client.put("/v1/project/4/rates", json=[rate]).status_code == 204
    expected = 409 if assignment in {"inactive", "removed"} else 204
    assert client.put("/v1/project/4/rates", json=[]).status_code == expected
    if expected == 409:
        saved = client.get("/v1/project/4/rates").json()
        assert len(saved) == 1
        assert saved[0]["user_id"] == 5
        assert saved[0]["hourly_rate"] == 2000


def test_other_tenant_task_does_not_start_project(api):  # noqa: F811
    client, _, engine = api
    client.app.include_router(router)
    with Session(engine) as session:
        session.get(Task, 4).project_id = 1
        session.get(Task, 4).status = Status.IN_PROGRESS
        session.commit()
    rate = {"user_id": 5, "role": "Backend", "hourly_rate": 1200}
    assert client.put("/v1/project/1/rates", json=[rate]).status_code == 204


def test_started_project_rejects_bulk_changes_atomically(api):  # noqa: F811
    client, _, engine = api
    client.app.include_router(router)
    rate = {"user_id": 5, "role": "Backend", "hourly_rate": 1200}
    assert client.put("/v1/project/1/rates", json=[rate]).status_code == 204
    with Session(engine) as session:
        session.get(Task, 2).status = Status.IN_PROGRESS
        session.commit()
    new_rate = {"user_id": 1, "role": "Backend", "hourly_rate": 900}
    assert client.put("/v1/project/1/rates", json=[new_rate]).status_code == 409
    assert client.get("/v1/project/1/rates").json()[0]["user_id"] == 5
    assert client.put("/v1/project/1/rates", json=[rate, new_rate]).status_code == 204
