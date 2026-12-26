import pytest
from sqlalchemy.orm import Session

from app.project.models import Project
from app.project.routes import router
from test.task_executor_access_test import api  # noqa: F401

SPECIALIST = {
    "user_id": 4,
    "threshold_hours": 2,
    "first_hours_coefficient": "1.5",
    "subsequent_hours_coefficient": "2",
    "application_order": "cumulative",
}
RULE = {"specialists": [SPECIALIST]}


def test_owner_saves_and_clears_specialist_overtime_rules(api):  # noqa: F811
    client, actor, _ = api
    client.app.include_router(router)
    url = "/v1/project/1/overtime-rule"
    assert client.get(url).status_code == 200
    assert client.get(url).json() is None
    assert client.put(url, json=RULE).status_code == 204
    assert client.get(url).json() == {
        "specialists": [
            {
                "user_id": 4,
                "threshold_hours": "2",
                "first_hours_coefficient": "1.5",
                "subsequent_hours_coefficient": "2",
                "application_order": "cumulative",
            }
        ]
    }
    empty = client.put(url, json={"specialists": []})
    assert empty.status_code == 204
    assert client.get(url).json() is None
    assert client.put(url, json=RULE).status_code == 204
    clear = client.put(
        url, content="null", headers={"Content-Type": "application/json"}
    )
    assert clear.status_code == 204
    assert client.get(url).json() is None
    actor["id"] = 4
    assert client.get(url).status_code == 403
    assert client.put(url, json=RULE).status_code == 403
    actor["id"] = 1
    assert client.get("/v1/project/3/overtime-rule").status_code == 404
    assert client.put("/v1/project/3/overtime-rule", json=RULE).status_code == 404


@pytest.mark.parametrize(
    "rule",
    [
        {"specialists": [{**SPECIALIST, "threshold_hours": -1}]},
        {"specialists": [{**SPECIALIST, "first_hours_coefficient": 0}]},
        {"specialists": [{**SPECIALIST, "subsequent_hours_coefficient": -2}]},
        {"specialists": [{**SPECIALIST, "application_order": "weekly"}]},
        {"specialists": [{**SPECIALIST, "unknown": 1}]},
        {"specialists": [SPECIALIST], "threshold_hours": 2},
    ],
)
def test_specialist_overtime_rule_validation(api, rule):  # noqa: F811
    client, _, _ = api
    client.app.include_router(router)
    response = client.put("/v1/project/1/overtime-rule", json=rule)
    assert response.status_code == 422


@pytest.mark.parametrize(
    "specialist",
    [
        {"user_id": 2, "threshold_hours": 1},
        {"user_id": 6, "threshold_hours": 1},
        {"user_id": 999, "threshold_hours": 1},
        {"user_id": 0, "threshold_hours": 1},
        {"user_id": 4, "first_hours_coefficient": 0},
    ],
)
def test_overtime_rule_rejects_invalid_specialists(api, specialist):  # noqa: F811
    client, _, _ = api
    client.app.include_router(router)
    response = client.put(
        "/v1/project/1/overtime-rule",
        json={"specialists": [specialist]},
    )
    assert response.status_code == 422


def test_overtime_rule_rejects_duplicate_specialists(api):  # noqa: F811
    client, _, _ = api
    client.app.include_router(router)
    specialist = {"user_id": 4, "threshold_hours": 1}
    response = client.put(
        "/v1/project/1/overtime-rule",
        json={"specialists": [specialist, specialist]},
    )
    assert response.status_code == 422


def test_statistics_expose_specialist_overtime_rules_to_internal_users(api):  # noqa: F811
    client, actor, engine = api
    client.app.include_router(router)
    client.put("/v1/project/1/overtime-rule", json=RULE)
    response = client.get("/v1/task/statistics?project_id=1")
    assert response.status_code == 200
    specialists = response.json()["overtime_rule"]["specialists"]
    assert specialists[0]["user_id"] == 4
    assert specialists[0]["application_order"] == "cumulative"
    actor["id"] = 2
    response = client.get("/v1/task/statistics?project_id=1")
    assert response.status_code == 200
    assert response.json()["overtime_rule"] is None
    assert response.json()["overtime"] is None
    actor["id"] = 1
    with Session(engine) as session:
        session.get(Project, 1).overtime_rule_settings = None
        session.commit()
    response = client.get("/v1/task/statistics?project_id=1")
    assert response.json()["overtime_rule"] is None


def test_legacy_project_wide_settings_are_ignored_on_read(api):  # noqa: F811
    client, _, engine = api
    client.app.include_router(router)
    with Session(engine) as session:
        session.get(Project, 1).overtime_rule_settings = {
            "threshold_hours": 2,
            "first_hours_coefficient": "1.5",
            "subsequent_hours_coefficient": "2",
            "application_order": "daily",
        }
        session.commit()
    response = client.get("/v1/project/1/overtime-rule")
    assert response.status_code == 200
    assert response.json() is None
