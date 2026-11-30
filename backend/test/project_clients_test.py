from sqlalchemy.orm import Session

from app.project.models import Project
from app.project.routes import router
from app.task.models import Task
from test.task_executor_access_test import api  # noqa: F401


def test_clients_have_equal_access_and_optional_contact_details(api):  # noqa: F811
    client, actor, engine = api
    client.app.include_router(router)
    actor["id"] = 1
    clients = [
        {
            "user_id": 2,
            "importance": "primary",
            "job_title": "Director",
            "contact_topics": "Contracts",
            "phone": "+7 999 123-45-67",
            "contact_time": "Weekdays 10-18 MSK",
        },
        {"user_id": 3, "importance": "secondary"},
    ]
    response = client.post(
        "/v1/project/create", json={"name": "Shared", "clients": clients}
    )
    assert response.status_code == 201
    project_id = response.json()["id"]
    with Session(engine) as session:
        task = session.get(Task, 1)
        task.project_id = project_id
        session.commit()
    for user_id in (2, 3):
        actor["id"] = user_id
        response = client.get(f"/v1/project/{project_id}")
        assert response.status_code == 200
        assert response.json()["clients"][0]["phone"] == clients[0]["phone"]
        assert client.get("/v1/task/1").status_code == 200
        assert (
            client.put(
                f"/v1/project/{project_id}/clients", json={"clients": []}
            ).status_code
            == 403
        )
    actor["id"] = 1
    clients[0]["importance"] = "secondary"
    clients[0]["phone"] = None
    assert (
        client.put(
            f"/v1/project/{project_id}/clients", json={"clients": clients}
        ).status_code
        == 204
    )
    assert client.get(f"/v1/project/{project_id}").json()["clients"][0]["phone"] is None
    assert (
        client.put(
            f"/v1/project/{project_id}/clients", json={"clients": [clients[1]]}
        ).status_code
        == 204
    )
    actor["id"] = 2
    assert client.get(f"/v1/project/{project_id}").status_code == 404
    assert client.get("/v1/task/1").status_code == 404


def test_client_validation_and_legacy_replacement(api):  # noqa: F811
    client, actor, engine = api
    client.app.include_router(router)
    actor["id"] = 1
    for user_id in (4, 6, 999):
        assert (
            client.put(
                "/v1/project/1/clients",
                json={"clients": [{"user_id": user_id, "importance": "primary"}]},
            ).status_code
            == 404
        )
    entry = {"user_id": 3, "importance": "secondary"}
    for entries in (
        [entry, entry],
        [{**entry, "importance": "other"}],
        [{**entry, "phone": "x" * 101}],
    ):
        assert (
            client.put("/v1/project/1/clients", json={"clients": entries}).status_code
            == 422
        )
    assert (
        client.put("/v1/project/3/clients", json={"clients": [entry]}).status_code
        == 404
    )
    assert (
        client.put("/v1/project/1/clients", json={"clients": [entry]}).status_code
        == 204
    )
    with Session(engine) as session:
        assert session.get(Project, 1).client_id is None
    actor["id"] = 2
    assert client.get("/v1/project/1").status_code == 404
    actor["id"] = 3
    assert client.get("/v1/project/1").status_code == 200
