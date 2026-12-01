from app.project.routes import router
from test.task_executor_access_test import api  # noqa: F401


def test_project_description_in_list_and_details(api):  # noqa: F811
    from sqlalchemy.orm import Session

    from app.project.models import Project

    client, actor, engine = api
    actor["id"] = 1
    description = "Описание проекта\nВторая строка"
    with Session(engine) as session:
        session.get(Project, 1).description = description
        session.get(Project, 2).description = None
        session.commit()
    projects = {project["id"]: project for project in client.get("/v1/project").json()}
    assert projects[1]["description"] == description
    assert projects[2]["description"] is None
    assert client.get("/v1/project/1").json()["description"] == description


def test_preliminary_estimate_uses_saved_rates_and_visible_tasks(api):  # noqa: F811
    from decimal import Decimal

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.executor.models import Executor
    from app.task.models import Status, Task

    client, actor, engine = api
    with Session(engine) as session:
        for executor in session.scalars(select(Executor)):
            executor.planned = Decimal("1.25")
            executor.hourly_rate = 100
            executor.hours = Decimal(99)
        session.get(Task, 1).estimated_budget = Decimal(999999)
        session.get(Task, 2).status = Status.BACKLOG
        session.commit()
    actor["id"] = 1
    assert Decimal(client.get("/v1/project/1").json()["preliminary_estimate"]) == 375
    for user_id in (1, 2, 4, 6):
        actor["id"] = user_id
        for project in client.get("/v1/project").json():
            assert sum(
                Decimal(task["preliminary_estimate"]) for task in project["tasks"]
            ) == Decimal(project["preliminary_estimate"])
    actor["id"] = 1
    assert Decimal(client.get("/v1/project/4").json()["preliminary_estimate"]) == 0
    actor["id"] = 2
    assert Decimal(client.get("/v1/project/1").json()["preliminary_estimate"]) == 250
    actor["id"] = 4
    assert Decimal(client.get("/v1/project/1").json()["preliminary_estimate"]) == 250
    actor["id"] = 6
    assert Decimal(client.get("/v1/project/3").json()["preliminary_estimate"]) == 125
    actor["id"] = 1
    with Session(engine) as session:
        for executor in session.scalars(select(Executor)):
            executor.hourly_rate = None
        session.commit()
    assert Decimal(client.get("/v1/project/1").json()["preliminary_estimate"]) == 0


def test_project_visibility_and_details(api):  # noqa: F811
    client, actor, _ = api
    client.app.include_router(router)
    for user_id, expected in [
        (1, {1, 2, 4}),
        (2, {1}),
        (3, {2}),
        (4, {1}),
        (5, {1}),
        (6, {3}),
    ]:
        actor["id"] = user_id
        response = client.get("/v1/project")
        assert response.status_code == 200
        assert {project["id"] for project in response.json()} == expected
    actor["id"] = 4
    project = client.get("/v1/project/1").json()
    assert [task["id"] for task in project["tasks"]] == [1]
    assert project["progress"] == 0
    assert client.get("/v1/project/2").status_code == 404
    assert client.get("/v1/project/3").status_code == 404


def test_create_project_restricts_roles_and_validates_client(api):  # noqa: F811
    from sqlalchemy.orm import Session

    from app.project.models import Project

    client, actor, engine = api
    client.app.include_router(router)
    for actor_id in (2, 4):
        actor["id"] = actor_id
        assert (
            client.post("/v1/project/create", json={"name": "Denied"}).status_code
            == 403
        )
    actor["id"] = 1
    for client_id in (4, 6, 999):
        assert (
            client.post(
                "/v1/project/create", json={"name": "Invalid", "client_id": client_id}
            ).status_code
            == 404
        )
    assert client.post("/v1/project/create", json={"name": "  "}).status_code == 422
    assert (
        client.post(
            "/v1/project/create", json={"name": "Invalid", "budget_hours": -1}
        ).status_code
        == 422
    )
    response = client.post(
        "/v1/project/create",
        json={
            "name": "  New project  ",
            "description": "Description",
            "client_id": 2,
            "budget_hours": "20.50",
            "budget": "1200.25",
            "deadline": "2026-12-01T00:00:00",
            "tenant_id": 2,
        },
    )
    assert response.status_code == 201
    with Session(engine) as session:
        project = session.get(Project, response.json()["id"])
        assert (project.name, project.tenant_id, project.client_id) == (
            "New project",
            1,
            2,
        )
        assert str(project.budget_hours) == "20.50"
        assert str(project.budget) == "1200.25"


def test_update_project_budget_permissions_and_values(api):  # noqa: F811
    client, actor, _ = api
    client.app.include_router(router)
    values = {"budget": "1500.25", "budget_hours": "12.50"}
    actor["id"] = 2
    assert client.patch("/v1/project/1/budget", json=values).status_code == 403
    actor["id"] = 1
    assert client.patch("/v1/project/3/budget", json=values).status_code == 404
    assert (
        client.patch("/v1/project/1/budget", json={**values, "budget": -1}).status_code
        == 422
    )
    assert client.patch("/v1/project/1/budget", json=values).status_code == 204
    project = client.get("/v1/project/1").json()
    assert project["budget"] == "1500.25"
    assert project["budget_hours"] == "12.50"
    assert (
        client.patch(
            "/v1/project/1/budget", json={"budget": None, "budget_hours": None}
        ).status_code
        == 204
    )
