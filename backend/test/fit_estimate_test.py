from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.project.models import ProjectRate
from app.project.routes import router as project_router
from app.task.models import Task, TaskActivity
from app.user.models import User
from test.task_executor_access_test import api  # noqa: F401


def prepare_rates(engine):
    with Session(engine) as session:
        for user_id, rate in ((1, 100), (4, 200), (5, 300), (6, 1)):
            session.get(User, user_id).hourly_rate = rate
        session.add(
            ProjectRate(project_id=1, user_id=4, role="Backend", hourly_rate=150)
        )
        session.commit()


def request(**overrides):
    return {
        "project_id": 1,
        "estimated_hours": "10",
        "estimated_budget": "1250",
        **overrides,
    }


def test_preview_matches_project_rates_and_does_not_write(api):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    response = client.post("/v1/task/fit-estimate", json=request())
    assert response.status_code == 200
    result = response.json()
    assert result["exact"]
    assert Decimal(result["planned_hours"]) == 10
    assert Decimal(result["planned_budget"]) == 1250
    assert {item["user_id"] for item in result["additions"]} == {1, 4}
    assert all(Decimal(item["planned"]) == 5 for item in result["additions"])
    assert all(Decimal(item["hours"]) == 0 for item in result["additions"])
    with Session(engine) as session:
        assert len(list(session.scalars(select(Executor)))) == 6
        assert list(session.scalars(select(TaskActivity))) == []


@pytest.mark.parametrize("qualification_enabled", [False, True])
def test_saved_and_draft_hours_are_fixed_including_history(
    api,  # noqa: F811
    monkeypatch,
    qualification_enabled,
):
    from app.shared.settings import settings

    monkeypatch.setattr(
        settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", qualification_enabled
    )
    client, _, engine = api
    prepare_rates(engine)
    with Session(engine) as session:
        assignment = session.scalar(select(Executor).where(Executor.task_id == 2))
        assignment.planned = Decimal("2.25")
        assignment.hourly_rate = 80
        version = session.get(Task, 2).version
        session.commit()
    response = client.post(
        "/v1/task/fit-estimate",
        json=request(
            qualification={},
            task_id=2,
            version=version,
            estimated_budget="1855",
            draft_executors=[
                {"user_id": 1, "role_in_task": "Backend", "planned": "1.25"}
            ],
        ),
    )
    result = response.json()
    assert response.status_code == 200
    assert [item["user_id"] for item in result["additions"]] == [5]
    assert Decimal(result["additions"][0]["planned"]) == Decimal("6.50")
    assert Decimal(result["planned_budget"]) == 2255
    assert not result["exact"]
    with Session(engine) as session:
        assignment = session.scalar(select(Executor).where(Executor.task_id == 2))
        assert assignment.planned == Decimal("2.25")
        assert assignment.hours == 1
        assert assignment.hourly_rate == 80
        assert assignment.removed


@pytest.mark.parametrize(
    "values, status",
    [
        ({"project_id": 3}, 404),
        ({"task_id": 4, "version": 1}, 404),
        ({"task_id": 1, "version": 999}, 409),
        (
            {
                "draft_executors": [
                    {"user_id": 6, "role_in_task": "Backend", "planned": "1"}
                ]
            },
            404,
        ),
        (
            {
                "draft_executors": [
                    {"user_id": 2, "role_in_task": "Backend", "planned": "1"}
                ]
            },
            404,
        ),
        ({"estimated_hours": "-1"}, 422),
    ],
)
def test_preview_scoping_and_validation(api, values, status):  # noqa: F811
    client, _, _ = api
    assert (
        client.post("/v1/task/fit-estimate", json=request(**values)).status_code
        == status
    )


@pytest.mark.parametrize("actor_id", [2, 4])
def test_preview_requires_owner(api, actor_id):  # noqa: F811
    client, actor, _ = api
    actor["id"] = actor_id
    assert client.post("/v1/task/fit-estimate", json=request()).status_code == 403


def test_rounding_and_unreachable_targets_are_reported(api):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    for hours, budget in (("0.01", "1.25"), ("10", "1"), ("0", "100")):
        result = client.post(
            "/v1/task/fit-estimate",
            json=request(estimated_hours=hours, estimated_budget=budget),
        ).json()
        assert not result["exact"]
        assert Decimal(result["hours_delta"]) == 0
        assert Decimal(result["budget_delta"]) != 0
        assert all(item["user_id"] in (1, 4, 5) for item in result["additions"])


def test_update_persists_only_new_assignments_and_keeps_existing_hours(api):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    original = client.get("/v1/task/1").json()
    payload = {
        key: original[key]
        for key in (
            "version",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "estimated_budget",
            "actual_budget",
            "estimated_hours",
            "actual_hours",
            "note",
            "task_images",
            "tags",
        )
    }
    payload["new_executors"] = [
        {
            "user_id": 1,
            "login": "user1",
            "role_in_task": "Backend",
            "hours": "0",
            "planned": "2.25",
            "hourly_rate": 1,
            "is_active": True,
        }
    ]
    assert client.put("/v1/task/1", json=payload).status_code == 200
    updated = client.get("/v1/task/1").json()
    assert [item for item in updated["executors"] if item["user_id"] != 1] == original[
        "executors"
    ]
    new = next(item for item in updated["executors"] if item["user_id"] == 1)
    assert (new["planned"], new["hours"], new["hourly_rate"]) == (2.25, 0, 100)
    payload["version"] = updated["version"]
    assert client.put("/v1/task/1", json=payload).status_code == 409


def test_preview_can_be_saved_in_new_task(api):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    result = client.post("/v1/task/fit-estimate", json=request()).json()
    response = client.post(
        "/v1/task/create",
        json={**request(), "title": "Fitted", "executors": result["additions"]},
    )
    assert response.status_code == 201
    task = client.get(f"/v1/task/{response.json()['id']}").json()
    assert Decimal(task["executors_estimated_hours"]) == 10
    assert Decimal(task["executors_estimated_budget"]) == 1250


def test_requested_role_counts_allow_more_than_two_people(api):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    response = client.post(
        "/v1/task/fit-estimate",
        json=request(
            role_requirements=[
                {"role": "executor", "count": 2},
                {"role": "Backend", "count": 1},
            ]
        ),
    )
    assert response.status_code == 200
    additions = response.json()["additions"]
    assert len(additions) == len({item["user_id"] for item in additions}) == 3
    assert sum(item["role_in_task"] == "executor" for item in additions) == 2
    assert sum(item["role_in_task"] == "Backend" for item in additions) == 1
    assert sum(Decimal(item["planned"]) for item in additions) == 10
    assert all(Decimal(item["planned"]) > 0 for item in additions)


def test_fit_estimate_can_assign_same_user_to_two_roles(api):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    with Session(engine) as session:
        session.add(
            ProjectRate(project_id=1, user_id=4, role="QA", hourly_rate=100)
        )
        session.commit()

    response = client.post(
        "/v1/task/fit-estimate",
        json=request(
            estimated_budget="1250",
            role_requirements=[
                {"role": "Backend", "count": 1},
                {"role": "QA", "count": 1},
            ],
        ),
    )

    assert response.status_code == 200, response.json()
    additions = response.json()["additions"]
    assert [(item["user_id"], item["role_in_task"]) for item in additions] == [
        (4, "Backend"),
        (4, "QA"),
    ]


@pytest.mark.parametrize(
    "requirements",
    [
        [{"role": "Missing", "count": 1}],
        [{"role": "Backend", "count": 2}],
        [{"role": "Backend", "count": 1}, {"role": "Backend", "count": 1}],
        [{"role": "Backend", "count": 0}],
        [{"role": "Backend", "count": 1.5}],
    ],
)
def test_unfillable_or_invalid_role_counts(api, requirements):  # noqa: F811
    client, _, engine = api
    prepare_rates(engine)
    response = client.post(
        "/v1/task/fit-estimate", json=request(role_requirements=requirements)
    )
    assert response.status_code == 422


def test_qualification_disabled_and_missing_policy_preserve_legacy(api, monkeypatch):  # noqa: F811
    from app.shared.settings import settings

    client, _, engine = api
    prepare_rates(engine)
    baseline = client.post("/v1/task/fit-estimate", json=request()).json()
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", False)
    disabled = client.post(
        "/v1/task/fit-estimate", json=request(qualification={"minimum_level": 5})
    ).json()
    assert disabled == baseline
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", True)
    assert client.post("/v1/task/fit-estimate", json=request()).json() == baseline
    assert all("qualification" not in item for item in baseline["additions"])


def test_qualification_admission_score_rates_and_hours(api, monkeypatch):  # noqa: F811
    from app.shared.settings import settings

    client, _, engine = api
    prepare_rates(engine)
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", True)
    with Session(engine) as session:
        session.get(User, 4).qualifications = [{"role": "Backend", "level": 3}]
        session.get(User, 5).qualifications = [{"role": "executor", "level": 5}]
        session.commit()
    result = client.post(
        "/v1/task/fit-estimate",
        json=request(
            qualification={"minimum_level": 3, "preferred_level": 4},
            role_requirements=[{"role": "Backend", "count": 1}],
        ),
    ).json()
    addition = result["additions"][0]
    assert addition["user_id"] == 4
    assert addition["qualification"] == {"level": 3, "score": "0.75", "risk": "high"}
    assert addition["hourly_rate"] == 150
    assert Decimal(addition["planned"]) == Decimal(result["planned_hours"]) == 10
    assert Decimal(result["planned_budget"]) == 1500
    response = client.post(
        "/v1/task/fit-estimate",
        json=request(
            qualification={"minimum_level": 4},
            role_requirements=[{"role": "Backend", "count": 1}],
        ),
    )
    assert response.status_code == 422


def test_qualification_breaks_budget_ties_and_reports_unknown(api, monkeypatch):  # noqa: F811
    from app.shared.settings import settings

    client, _, engine = api
    prepare_rates(engine)
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", True)
    with Session(engine) as session:
        session.get(User, 5).hourly_rate = 100
        session.get(User, 5).qualifications = [{"role": "executor", "level": 5}]
        session.commit()
    result = client.post(
        "/v1/task/fit-estimate", json=request(estimated_budget="1000", qualification={})
    ).json()
    assert [item["user_id"] for item in result["additions"]] == [5]
    assert result["additions"][0]["qualification"]["risk"] == "low"
    result = client.post(
        "/v1/task/fit-estimate",
        json=request(
            qualification={}, role_requirements=[{"role": "Backend", "count": 1}]
        ),
    ).json()
    assert result["additions"][0]["qualification"] == {"score": "0", "risk": "unknown"}


def test_qualification_is_specific_to_the_assignment_role(api, monkeypatch):  # noqa: F811
    from app.shared.settings import settings

    client, _, engine = api
    prepare_rates(engine)
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", True)
    with Session(engine) as session:
        candidate = session.get(User, 4)
        candidate.qualifications = [
            {"role": "Backend", "level": 4},
            {"role": "QA", "level": 2},
        ]
        candidate.qualification_level = 5
        session.add(ProjectRate(project_id=1, user_id=4, role="QA", hourly_rate=150))
        session.add(
            ProjectRate(project_id=1, user_id=4, role="Design", hourly_rate=150)
        )
        session.commit()
    for role, level in (("Backend", 4), ("QA", 2), ("Design", None)):
        response = client.post(
            "/v1/task/fit-estimate",
            json=request(
                estimated_budget="1500",
                qualification={},
                role_requirements=[{"role": role, "count": 1}],
            ),
        )
        assert response.status_code == 200
        addition = response.json()["additions"][0]
        assert addition["user_id"] == 4
        assert addition["qualification"].get("level") == level
    response = client.post(
        "/v1/task/fit-estimate",
        json=request(
            qualification={"minimum_level": 3},
            role_requirements=[{"role": "QA", "count": 1}],
        ),
    )
    assert response.status_code == 422


@pytest.mark.parametrize("mode, expected_score", [("coefficients", 0), ("standard", 1)])
def test_project_calculation_mode(api, monkeypatch, mode, expected_score):  # noqa: F811
    from app.shared.settings import settings

    client, _, engine = api
    client.app.include_router(project_router)
    url = "/v1/project/1/qualification-settings"
    assert client.get(url).json() == {"mode": "standard", "coefficients": []}
    assert (
        client.put(
            url,
            json={
                "mode": mode,
                "coefficients": [{"role": "Backend", "level": 5, "coefficient": 0}],
            },
        ).status_code
        == 204
    )
    assert client.get(url).json() == {
        "mode": mode,
        "coefficients": [{"role": "Backend", "level": 5, "coefficient": "0"}],
    }
    prepare_rates(engine)
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", True)
    with Session(engine) as session:
        session.get(User, 1).qualifications = [{"role": "executor", "level": 3}]
        session.get(User, 4).qualifications = [{"role": "Backend", "level": 5}]
        session.commit()

    response = client.post(
        "/v1/task/fit-estimate",
        json=request(
            role_requirements=[
                {"role": "executor", "count": 1},
                {"role": "Backend", "count": 1},
            ],
            **({"qualification": {}} if mode == "standard" else {}),
        ),
    )
    assert response.status_code == 200
    result = response.json()
    assert result["exact"]
    assert {
        item["role_in_task"]: Decimal(item["qualification"]["score"])
        for item in result["additions"]
    } == {"executor": Decimal("0.6"), "Backend": Decimal(expected_score)}


def test_project_settings_require_owner_in_tenant(api):  # noqa: F811
    client, actor, _ = api
    client.app.include_router(project_router)
    url = "/v1/project/3/qualification-settings"
    assert client.get(url).status_code == 404
    assert client.put(url, json={"mode": "standard"}).status_code == 404
    actor["id"] = 4
    url = "/v1/project/1/qualification-settings"
    assert client.get(url).status_code == 403
    assert client.put(url, json={"mode": "standard"}).status_code == 403


@pytest.mark.parametrize(
    "coefficients",
    [
        [{"role": "Backend", "level": 5, "coefficient": 1.1}],
        [
            {"role": "Backend", "level": 5, "coefficient": 0},
            {"role": " Backend ", "level": 5, "coefficient": 1},
        ],
    ],
)
def test_project_coefficients_validation(api, coefficients):  # noqa: F811
    client, _, _ = api
    client.app.include_router(project_router)
    response = client.put(
        "/v1/project/1/qualification-settings",
        json={"mode": "coefficients", "coefficients": coefficients},
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "policy",
    [
        {"minimum_level": 0},
        {"preferred_level": 6},
        {"minimum_level": True},
        {"preferred_level": 1.5},
    ],
)
def test_qualification_validation(api, policy):  # noqa: F811
    client, _, _ = api
    assert (
        client.post(
            "/v1/task/fit-estimate", json=request(qualification=policy)
        ).status_code
        == 422
    )


@pytest.mark.parametrize("enabled", [False, True])
def test_fit_options_follow_server_flag(api, monkeypatch, enabled):  # noqa: F811
    from app.shared.settings import settings

    client, _, _ = api
    monkeypatch.setattr(settings, "FIT_ESTIMATE_QUALIFICATION_ENABLED", enabled)
    response = client.get("/v1/task/fit-estimate/options")
    assert response.status_code == 200
    assert response.json() == {"qualification_enabled": enabled}


@pytest.mark.parametrize("actor_id", [2, 4])
def test_fit_options_require_owner(api, actor_id):  # noqa: F811
    client, actor, _ = api
    actor["id"] = actor_id
    assert client.get("/v1/task/fit-estimate/options").status_code == 403
