from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.task.models import Task, TaskActivity

pytest_plugins = ["test.task_executor_access_test"]


def prepare(engine):
    with Session(engine) as session:
        session.get(Task, 1).description = "Build the reports"
        for assignment in session.scalars(select(Executor)):
            assignment.planned = Decimal(5)
            assignment.hourly_rate = 100
        session.commit()


def notifications(client):
    response = client.get("/v1/executor/planned-hours/notifications")
    assert response.status_code == 200, response.text
    return response.json()


def propose(client, item, hours="8.50"):
    return client.post(
        f"/v1/executor/planned-hours/{item['assignment_id']}/dispute",
        json={
            "task_id": item["task_id"],
            "version": item["version"],
            "hours": hours,
            "reason": "Reports need more work",
        },
    )


def decide(client, item, decision="accepted"):
    return client.post(
        f"/v1/executor/planned-hours/{item['assignment_id']}/decision",
        json={
            "task_id": item["task_id"],
            "review_id": item["review_id"],
            "decision": decision,
        },
    )


def test_proposal_meeting_and_acceptance_are_audited_and_projected(api):
    client, actor, engine = api
    prepare(engine)
    actor["id"] = 4
    (item,) = notifications(client)
    assert item["description"] == "Build the reports"
    assert item["can_dispute"] is True
    assert item["project_budget"] is None
    assert propose(client, item).status_code == 204
    assert propose(client, item).status_code == 409
    actor["id"] = 1
    pending = next(
        row
        for row in notifications(client)
        if row["assignment_id"] == item["assignment_id"]
    )
    assert pending["status"] == "pending"
    assert Decimal(pending["project_hours"]) == 15
    assert Decimal(pending["proposed_project_hours"]) == Decimal("18.50")
    assert Decimal(pending["project_budget"]) == 1500
    assert Decimal(pending["proposed_project_budget"]) == 1850
    assert decide(client, pending, "meeting").status_code == 204
    assert decide(client, pending).status_code == 409
    actor["id"] = 4
    (meeting,) = notifications(client)
    assert meeting["status"] == "meeting"
    assert meeting["can_dispute"] is True
    assert Decimal(meeting["planned"]) == 5
    actor["id"] = 1
    assert decide(client, meeting).status_code == 204
    assert decide(client, meeting).status_code == 409
    accepted = next(
        row
        for row in notifications(client)
        if row["assignment_id"] == item["assignment_id"]
    )
    assert accepted["status"] == "accepted"
    assert Decimal(accepted["planned"]) == Decimal("8.50")
    assert Decimal(accepted["project_budget"]) == 1850
    with Session(engine) as session:
        assignment = session.get(Executor, item["assignment_id"])
        assert assignment.hours == 1
        assert len(list(session.scalars(select(TaskActivity)))) == 3


@pytest.mark.parametrize("actor_id,expected", [(1, 2), (2, 0), (4, 1), (5, 1), (6, 1)])
def test_notifications_scope(api, actor_id, expected):
    client, actor, engine = api
    prepare(engine)
    actor["id"] = actor_id
    rows = notifications(client)
    assert len(rows) == expected
    assert all(item["task_id"] != 7 for item in rows)


def test_proposal_permissions_validation_and_stale_estimates(api):
    client, actor, engine = api
    prepare(engine)
    actor["id"] = 4
    (item,) = notifications(client)
    actor["id"] = 5
    assert propose(client, item).status_code == 403
    actor["id"] = 6
    assert propose(client, item).status_code == 404
    actor["id"] = 2
    assert propose(client, item).status_code == 403
    actor["id"] = 4
    assert propose(client, item, "-1").status_code == 422
    assert propose(client, item, "1.001").status_code == 422
    assert propose(client, item).status_code == 204
    (pending,) = notifications(client)
    assert decide(client, pending).status_code == 403
    with Session(engine) as session:
        session.get(Executor, item["assignment_id"]).planned = 7
        session.commit()
    actor["id"] = 1
    assert decide(client, pending).status_code == 409
    actor["id"] = 4
    (updated,) = notifications(client)
    assert updated["status"] == "assigned"
    assert propose(client, item).status_code == 409
    assert propose(client, updated, "0").status_code == 204


def test_started_work_disables_and_rejects_hours_dispute(api):
    client, actor, engine = api
    prepare(engine)
    actor["id"] = 4
    (item,) = notifications(client)
    with Session(engine) as session:
        session.get(Executor, item["assignment_id"]).hours = Decimal("0.25")
        session.commit()

    (updated,) = notifications(client)
    assert updated["can_dispute"] is False
    assert propose(client, updated).status_code == 409


def test_removed_assignment_and_client_history(api):
    client, actor, engine = api
    prepare(engine)
    actor["id"] = 4
    (item,) = notifications(client)
    assert propose(client, item).status_code == 204
    (pending,) = notifications(client)
    actor["id"] = 2
    assert all(
        row["kind"] != "planned_hours_review"
        for row in client.get("/v1/task/1/activity").json()
    )
    with Session(engine) as session:
        session.get(Executor, item["assignment_id"]).removed = True
        session.commit()
    actor["id"] = 1
    assert decide(client, pending).status_code == 404
