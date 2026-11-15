from sqlalchemy.orm import Session

from app.project.routes import router
from app.user.models import User
from test.task_executor_access_test import api  # noqa: F401


def test_project_rates_are_scoped_and_assignment_keeps_snapshot(api):  # noqa: F811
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
    assert client.get("/v1/task/2").json()["executors_actual_budget"] == "2400.00"

    fallback = client.post(
        "/v1/executor/create",
        json={**payload, "task_id": 5, "role_in_task": "Frontend"},
    )
    assert fallback.status_code == 201
    assert fallback.json()["hourly_rate"] == 700
