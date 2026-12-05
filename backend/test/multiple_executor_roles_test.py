import pytest
from sqlalchemy.orm import Session

from app.project.routes import router as project_router
from app.user.models import User
from test.task_executor_access_test import api  # noqa: F401


def qualify(engine):
    """Give the fixture specialist two permitted roles."""
    with Session(engine) as session:
        session.get(User, 5).qualifications = [
            {"role": "Backend", "level": 3},
            {"role": "QA", "level": 2},
        ]
        session.commit()


def test_separate_roles_keep_rates_hours_and_removal_independent(api):  # noqa: F811
    client, actor, engine = api
    actor["id"] = 1
    qualify(engine)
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
            "today_hours_to_add": 1,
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
