from asyncio import run
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.project.routes import router as project_router
from app.task.models import Task
from app.task.repository import TaskRepository
from app.user.models import User
from test.task_executor_access_test import api, async_session_adapter  # noqa: F401


def qualify(engine):
    """Give the fixture specialist two permitted roles."""
    with Session(engine) as session:
        session.get(User, 5).qualifications = [
            {"role": "Backend", "level": 3},
            {"role": "QA", "level": 2},
        ]
        session.commit()


def test_in_memory_totals_count_latest_plan_and_all_actual_hours():
    assignments = [
        Executor(user_id=5, task_id=2, tenant_id=1, role_in_task="QA",
                 assigned_at=datetime(2026, 2, 1, tzinfo=UTC), planned=5, hours=3),
        Executor(user_id=5, task_id=2, tenant_id=1, role_in_task="QA",
                 assigned_at=datetime(2026, 1, 1, tzinfo=UTC), planned=2, hours=1),
    ]
    assignments[0].id = 1
    assignments[1].id = 2
    assert TaskRepository.calculate_executor_totals(assignments)[:2] == (5, 4)


def test_task_totals_use_latest_plan_and_all_actual_hours(api):  # noqa: F811
    client, actor, engine = api
    actor["id"] = 1
    with Session(engine) as session:
        session.add_all([
            Executor(user_id=5, task_id=2, tenant_id=1, role_in_task="QA",
                     assigned_at=datetime(2026, 2, 1, tzinfo=UTC), planned=5,
                     hours=3, hourly_rate=100, removed=False),
            Executor(user_id=5, task_id=2, tenant_id=1, role_in_task="QA",
                     assigned_at=datetime(2026, 1, 1, tzinfo=UTC), planned=2,
                     hours=1, hourly_rate=100, removed=True),
        ])
        session.commit()
    task = client.get("/v1/task/2").json()
    qa = next(entry for entry in task["executors"] if entry["role_in_task"] == "QA")
    assert float(qa["planned"]) == 5
    assert float(qa["hours"]) == 4
    assert float(task["executors_estimated_hours"]) == 5
    assert float(task["executors_estimated_budget"]) == 500
    response = client.put("/v1/executor/hours/add", json={
        "task_id": 2, "user_id": 5, "id": qa["id"], "today_hours_to_add": 1,
    })
    assert response.status_code == 200, response.json()
    assert float(response.json()["all_planned"]) == 5


def test_task_id_filter_combines_with_other_filters(api):  # noqa: F811
    client, actor, _ = api
    actor["id"] = 1
    response = client.get("/v1/task/all", params={"ids": "1,2", "q": "Task 1"})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [1]
    assert response.json()["total"] == 1
    response = client.get("/v1/task/all", params={"ids": "1,2", "user_ids": "5"})
    assert [item["id"] for item in response.json()["items"]] == [1]


def test_separate_roles_keep_rates_hours_and_removal_independent(api):  # noqa: F811
    client, actor, engine = api
    actor["id"] = 1
    qualify(engine)
    with Session(engine) as session:
        session.get(Task, 2).estimated_hours = 7
        session.get(Task, 2).due_date = datetime.now(UTC) + timedelta(days=1)
        session.commit()

    def candidate_hours():
        with Session(engine) as session:
            repo = TaskRepository(async_session_adapter(session))
            candidates = run(repo.get_planned_hours_candidates(session.get(User, 1)))
            row = next(row for row in candidates if row["task_id"] == 2)
            return row["estimated_hours"], row["actual_hours"]

    client.app.include_router(project_router)
    rates = [
        {"user_id": 5, "role": "Backend", "hourly_rate": 1200},
        {"user_id": 5, "role": "QA", "hourly_rate": 800},
    ]
    assert client.put("/v1/project/1/rates", json=rates).status_code == 204
    assignments = []
    for role in ("Backend", "QA"):
        response = client.post(
            "/v1/executor/create",
            json={
                "task_id": 2,
                "login": "user5",
                "role_in_task": role,
                "hours": 0,
                "planned": 2,
            },
        )
        assert response.status_code == 201, response.json()
        assignments.append(response.json())
    backend, qa = assignments
    assert backend["id"] != qa["id"]
    response = client.put(
        "/v1/executor/hours/add",
        json={
            "task_id": 2,
            "user_id": 5,
            "id": qa["id"],
            "today_hours_to_add": 3,
        },
    )
    assert response.status_code == 200, response.json()
    assert response.json()["hourly_rate"] == 800
    assert (
        client.post(
            "/v1/executor/remove",
            json={
                "task_id": 2,
                "user_id": 5,
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v1/executor/remove",
            json={
                "task_id": 2,
                "user_id": 5,
                "assignment_id": qa["id"],
            },
        ).status_code
        == 200
    )
    saved = {
        entry["id"]: entry for entry in client.get("/v1/task/2").json()["executors"]
    }
    assert not saved[backend["id"]]["removed"]
    assert saved[qa["id"]]["removed"]
    before = client.get("/v1/task/2").json()
    assert candidate_hours() == (7, 4)
    assert (
        client.post(
            "/v1/executor/reassign",
            json={
                "task_id": 2,
                "user_id": 5,
                "assignment_id": qa["id"],
            },
        ).status_code
        == 200
    )
    restored = client.get("/v1/task/2").json()
    assert candidate_hours() == (7, 4)
    assert float(restored["executors_actual_hours"]) == 4
    assert float(restored["executors_actual_budget"]) == 2400
    assert restored["executors_estimated_hours"] == before["executors_estimated_hours"]
    assert float(restored["estimated_hours"]) == 7
    restored_qa = next(e for e in restored["executors"] if e["role_in_task"] == "QA")
    assert float(restored_qa["hours"]) == 3
    assert float(restored_qa["planned"]) == 2
    response = client.put(
        "/v1/executor/hours/add",
        json={"task_id": 2, "user_id": 5, "id": restored_qa["id"], "today_hours_to_add": 2},
    )
    assert response.status_code == 200, response.json()
    restored = client.get("/v1/task/2").json()
    assert candidate_hours() == (7, 6)
    restored_qa = next(e for e in restored["executors"] if e["role_in_task"] == "QA")
    assert float(restored_qa["hours"]) == 5
    assert float(restored_qa["planned"]) == 2
    restored_backend = next(e for e in restored["executors"] if e["role_in_task"] == "Backend")
    assert float(restored_backend["hours"] or 0) == 0
    assert float(restored["executors_actual_hours"]) == 6
    assert float(restored["executors_actual_budget"]) == 4000
    assert float(response.json()["all_hours"]) == 6
    assert restored["executors_estimated_hours"] == before["executors_estimated_hours"]
    assert float(restored["estimated_hours"]) == 7
    listed = next(t for t in client.get("/v1/task/all").json()["items"] if t["id"] == 2)
    listed_qa = next(e for e in listed["executors"] if e["role_in_task"] == "QA")
    assert float(listed_qa["hours"]) == 5
    assert float(listed_qa["planned"]) == 2
    with Session(engine) as session:
        old = session.get(Executor, qa["id"])
        new = session.get(Executor, restored_qa["id"])
        assert (float(old.hours), float(new.hours)) == (3, 2)
        assert (float(old.planned), float(new.planned)) == (2, 2)
    assert client.post(
        "/v1/executor/remove",
        json={"task_id": 2, "user_id": 5, "assignment_id": restored_qa["id"]},
    ).status_code == 200
    assert client.post(
        "/v1/executor/reassign",
        json={"task_id": 2, "user_id": 5, "assignment_id": restored_qa["id"]},
    ).status_code == 200
    restored_again = client.get("/v1/task/2").json()
    qa_again = next(e for e in restored_again["executors"] if e["role_in_task"] == "QA")
    assert float(qa_again["planned"]) == 2
    assert float(qa_again["hours"]) == 5
    assert restored_again["executors_estimated_hours"] == before["executors_estimated_hours"]
    assert float(restored_again["executors_actual_hours"]) == 6
    assert (
        client.post(
            "/v1/executor/create",
            json={
                "task_id": 2,
                "login": "user5",
                "role_in_task": "QA",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/v1/executor/create",
            json={
                "task_id": 2,
                "login": "user5",
                "role_in_task": "DevOps",
            },
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "roles, expected",
    [
        (["Backend", "QA"], 201),
        (["Backend", "Backend"], 422),
        (["Backend", "DevOps"], 422),
    ],
)
def test_inline_roles_validate_pairs_and_qualifications(api, roles, expected):  # noqa: F811
    client, actor, engine = api
    actor["id"] = 1
    qualify(engine)
    response = client.post(
        "/v1/task/create",
        json={
            "title": "Multiple roles",
            "project_id": 1,
            "executors": [
                {
                    "user_id": 5,
                    "login": "user5",
                    "role_in_task": role,
                    "is_active": True,
                    "hours": 0,
                    "planned": 2,
                }
                for role in roles
            ],
        },
    )
    assert response.status_code == expected, response.json()
