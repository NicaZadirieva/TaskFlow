import pytest
from app.knowledge.routes import notification_router, router, selection_router
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.knowledge.models import KnowledgeQuestion
from app.project.models import ProjectClient
from app.project.routes import router as project_router
from app.tenant.routes import router as tenant_router
from test.task_executor_access_test import api  # noqa: F401


@pytest.fixture
def knowledge_api(api):  # noqa: F811
    client, actor, engine = api
    client.app.include_router(router)
    client.app.include_router(selection_router)
    client.app.include_router(notification_router)
    client.app.include_router(project_router)
    client.app.include_router(tenant_router)
    return client, actor, engine


def create_question(client):
    entry = client.post(
        "/v1/project/1/knowledge",
        json={"title": "Payments", "description": "Need payment rules"},
    )
    assert entry.status_code == 201, entry.text
    question = client.post(
        f"/v1/project/1/knowledge/{entry.json()['id']}/questions",
        json={"text": "Which currency?", "task_id": 1},
    )
    assert question.status_code == 201, question.text
    return question.json()["id"]


def test_executor_records_missing_knowledge_and_multiple_client_answers(knowledge_api):
    client, actor, engine = knowledge_api
    actor["id"] = 4
    question_id = create_question(client)
    url = f"/v1/project/1/knowledge/questions/{question_id}"
    for name, job in [("Ivan Ivanov", "Director"), ("Anna Petrova", None)]:
        answer = client.post(
            url + "/answers",
            json={
                "text": "RUB",
                "is_client": True,
                "client_name": name,
                "client_job_title": job,
            },
        )
        assert answer.status_code == 201, answer.text
        assert answer.json()["client_name"] == name
        assert answer.json()["created_by"] == 4
    accepted = answer.json()["id"]
    assert (
        client.post(url + "/resolve", json={"accepted_answer_id": accepted}).status_code
        == 204
    )
    data = client.get("/v1/project/1/knowledge").json()[0]["questions"][0]
    assert data["resolved"] and data["accepted_answer_id"] == accepted
    assert data["resolved_by"] == 4 and data["resolved_at"]
    assert len(data["answers"]) == 2
    assert (
        client.post(url + "/answers", json={"text": "Late answer"}).status_code == 409
    )
    assert client.post(url + "/resolve", json={"reason": "Again"}).status_code == 409
    with Session(engine) as session:
        assert session.get(KnowledgeQuestion, question_id).task_id == 1


def test_clients_cannot_impersonate_others_and_cannot_close_questions(knowledge_api):
    client, actor, engine = knowledge_api
    question_id = create_question(client)
    with Session(engine) as session:
        session.add(
            ProjectClient(
                project_id=1, user_id=3, importance="secondary", job_title="Director"
            )
        )
        session.commit()
    url = f"/v1/project/1/knowledge/questions/{question_id}"
    for user_id, job in [(2, None), (3, "Director")]:
        actor["id"] = user_id
        answer = client.post(url + "/answers", json={"text": "Confirmed"})
        assert answer.status_code == 201, answer.text
        assert answer.json()["is_client"] is True
        assert answer.json()["client_name"] == f"User {user_id}"
        assert answer.json()["client_job_title"] == job
        assert client.post(url + "/resolve", json={"reason": "Done"}).status_code == 403
        assert (
            client.post(
                "/v1/project/1/knowledge", json={"title": "No", "description": "No"}
            ).status_code
            == 403
        )
    answer = client.post(
        url + "/answers",
        json={"text": "Confirmed", "is_client": True, "client_name": "Someone else"},
    )
    assert answer.json()["client_name"] == "User 3"


@pytest.mark.parametrize("user_id,project_id", [(6, 1), (2, 2), (4, 2), (4, 3)])
def test_project_scope(knowledge_api, user_id, project_id):
    client, actor, _ = knowledge_api
    question_id = create_question(client)
    actor["id"] = user_id
    base = f"/v1/project/{project_id}/knowledge"
    assert client.get(base).status_code == 404
    assert (
        client.post(base, json={"title": "No", "description": "No"}).status_code == 404
    )
    assert (
        client.post(
            base + f"/questions/{question_id}/answers", json={"text": "No"}
        ).status_code
        == 404
    )


def test_question_and_answer_validation_and_authorization(knowledge_api):
    client, actor, _ = knowledge_api
    actor["id"] = 4
    first = create_question(client)
    second = create_question(client)
    base = "/v1/project/1/knowledge"
    url = base + f"/questions/{first}"
    other_answer = client.post(
        base + f"/questions/{second}/answers", json={"text": "Other"}
    ).json()["id"]
    for payload in [
        {},
        {"reason": "   "},
        {"accepted_answer_id": other_answer},
        {"accepted_answer_id": 999},
    ]:
        assert client.post(url + "/resolve", json=payload).status_code == 422
    for payload in [
        {"text": "   "},
        {"text": "No name", "is_client": True},
        {"text": "Wrong flag", "client_name": "Client"},
    ]:
        assert client.post(url + "/answers", json=payload).status_code == 422
    entry = client.get(base).json()[0]["id"]
    for task_id in [2, 3, 4, 999]:
        assert (
            client.post(
                base + f"/{entry}/questions",
                json={"text": "No access", "task_id": task_id},
            ).status_code
            == 404
        )
    actor["id"] = 5
    assert (
        client.post(url + "/resolve", json={"reason": "Another executor"}).status_code
        == 403
    )
    actor["id"] = 1
    assert (
        client.post(url + "/resolve", json={"reason": "Explained offline"}).status_code
        == 204
    )
    data = client.get(base).json()[0]["questions"][0]
    assert (
        data["resolution_reason"] == "Explained offline"
        and data["accepted_answer_id"] is None
    )
    assert (
        client.post(
            "/v1/project/2/knowledge/questions/" + str(second) + "/answers",
            json={"text": "Wrong project"},
        ).status_code
        == 404
    )


def test_task_selection_risk_notifications_and_tenant_threshold(knowledge_api):
    client, actor, _engine = knowledge_api
    actor["id"] = 4
    ids = []
    questions = []
    for index in range(3):
        entry = client.post(
            "/v1/project/1/knowledge",
            json={"title": f"Need {index}", "description": "Details"},
        ).json()
        ids.append(entry["id"])
        question = client.post(
            f"/v1/project/1/knowledge/{entry['id']}/questions",
            json={"text": "Explain", "task_id": 1},
        ).json()
        questions.append(question["id"])
    assert (
        client.put("/v1/task/1/knowledge", json={"knowledge_ids": ids}).status_code
        == 204
    )
    assert client.get("/v1/task/1/knowledge").json()["knowledge_ids"] == ids
    actor["id"] = 5
    assert client.get("/v1/task/1/knowledge").json()["knowledge_ids"] == []
    assert (
        client.put("/v1/task/1/knowledge", json={"knowledge_ids": ids}).status_code
        == 204
    )
    actor["id"] = 1
    data = client.get("/v1/task/1").json()
    assert data["missing_knowledge_count"] == 3 and data["knowledge_high_risk"] is True
    tasks = client.get("/v1/task/all").json()["items"]
    assert (
        next(task for task in tasks if task["id"] == 1)["knowledge_high_risk"] is True
    )
    project_task = next(
        task for task in client.get("/v1/project/1").json()["tasks"] if task["id"] == 1
    )
    assert (
        project_task["missing_knowledge_count"] == 3
        and project_task["knowledge_high_risk"] is True
    )
    notifications = client.get("/v1/knowledge/notifications").json()
    assert {item["executor_name"] for item in notifications} == {"User 4", "User 5"}
    assert all(len(item["knowledge"]) == 3 for item in notifications)
    assert (
        client.put(
            "/v1/tenant/knowledge-settings", json={"knowledge_risk_threshold": 4}
        ).status_code
        == 204
    )
    assert (
        client.get("/v1/tenant/knowledge-settings").json()["knowledge_risk_threshold"]
        == 4
    )
    settings = client.get("/v1/tenant/knowledge-settings").json()
    assert settings["timezone"] == "Europe/Moscow"
    assert (
        client.put(
            "/v1/tenant/knowledge-settings",
            json={"knowledge_risk_threshold": 4, "timezone": "Asia/Yekaterinburg"},
        ).status_code
        == 204
    )
    assert client.get("/v1/tenant/knowledge-settings").json()["timezone"] == "Asia/Yekaterinburg"
    assert (
        client.put(
            "/v1/tenant/knowledge-settings", json={"knowledge_risk_threshold": 2}
        ).status_code
        == 204
    )
    assert client.get("/v1/tenant/knowledge-settings").json()["timezone"] == "Asia/Yekaterinburg"
    assert client.get("/v1/task/1").json()["knowledge_high_risk"] is False
    assert (
        client.put(
            "/v1/tenant/knowledge-settings", json={"knowledge_risk_threshold": 2}
        ).status_code
        == 204
    )
    assert client.get("/v1/task/1").json()["knowledge_high_risk"] is True
    for question_id in questions:
        assert (
            client.post(
                f"/v1/project/1/knowledge/questions/{question_id}/resolve",
                json={"reason": "Explained"},
            ).status_code
            == 204
        )
    assert client.get("/v1/task/1").json()["missing_knowledge_count"] == 0
    assert client.get("/v1/knowledge/notifications").json() == []
    actor["id"] = 6
    assert (
        client.get("/v1/tenant/knowledge-settings").json()["knowledge_risk_threshold"]
        == 3
    )
    assert client.get("/v1/knowledge/notifications").json() == []


def test_project_needs_can_be_listed_and_closed_with_project_access(knowledge_api):
    client, actor, _engine = knowledge_api
    actor["id"] = 4
    entry = client.post(
        "/v1/project/1/knowledge",
        json={"title": "Need", "description": "Need details"},
    ).json()
    assert client.put(
        "/v1/task/1/knowledge", json={"knowledge_ids": [entry["id"]]}
    ).status_code == 204
    needs_url = "/v1/project/1/knowledge/needs"
    needs = client.get(needs_url)
    assert needs.status_code == 200
    assert needs.json() == [{
        "user_id": 4,
        "task_id": 1,
        "task_title": "Task 1",
        "knowledge_id": entry["id"],
        "knowledge_title": "Need",
        "status": "open",
    }]
    actor["id"] = 1
    assert client.get(needs_url).json()[0]["user_id"] == 4
    update_url = f"{needs_url}/1/{entry['id']}"
    assert client.patch(update_url, json={"status": "satisfied", "user_id": 4}).status_code == 204
    actor["id"] = 4
    assert client.get(needs_url).json()[0]["status"] == "satisfied"
    assert client.patch(update_url, json={"status": "open", "user_id": 5}).status_code == 403
    assert client.get("/v1/project/2/knowledge/needs").status_code == 404


def test_knowledge_archive_restore_and_delete_permissions(knowledge_api):
    client, actor, _engine = knowledge_api
    actor["id"] = 4
    entry = client.post(
        "/v1/project/1/knowledge",
        json={"title": "Archive me", "description": "Details"},
    ).json()
    archive_url = f"/v1/project/1/knowledge/{entry['id']}/archive"
    delete_url = f"/v1/project/1/knowledge/{entry['id']}"
    actor["id"] = 5
    assert client.patch(archive_url, params={"archived": True}).status_code == 403
    assert client.delete(delete_url).status_code == 403
    actor["id"] = 4
    assert client.patch(archive_url, params={"archived": True}).status_code == 204
    assert client.get("/v1/project/1/knowledge").json()[0]["is_archived"] is True
    actor["id"] = 1
    assert client.patch(archive_url, params={"archived": False}).status_code == 204
    assert client.get("/v1/project/1/knowledge").json()[0]["is_archived"] is False
    assert client.delete(delete_url).status_code == 204
    assert client.get("/v1/project/1/knowledge").json() == []
    assert client.delete(delete_url).status_code == 404


def test_project_activity_is_visible_independently_of_unread_notifications(knowledge_api):
    client, actor, _engine = knowledge_api
    actor["id"] = 4
    entry = client.post(
        "/v1/project/1/knowledge",
        json={"title": "Timeline entry", "description": "Details"},
    ).json()
    assert client.put(
        "/v1/task/1/knowledge", json={"knowledge_ids": [entry["id"]]}
    ).status_code == 204
    question = client.post(
        f"/v1/project/1/knowledge/{entry['id']}/questions",
        json={"text": "Timeline question", "task_id": 1},
    ).json()
    answer = client.post(
        f"/v1/project/1/knowledge/questions/{question['id']}/answers",
        json={"text": "Timeline answer"},
    ).json()
    assert answer["text"] == "Timeline answer"
    assert client.post(
        f"/v1/project/1/knowledge/questions/{question['id']}/resolve",
        json={"accepted_answer_id": answer["id"]},
    ).status_code == 204
    assert client.patch(
        f"/v1/project/1/knowledge/needs/1/{entry['id']}",
        json={"status": "satisfied"},
    ).status_code == 204
    actor["id"] = 1
    notifications = client.get("/v1/knowledge/events").json()
    for notification in notifications:
        client.post(f"/v1/knowledge/events/{notification['id']}/read")
    actor["id"] = 4
    activity = client.get("/v1/project/1/knowledge/activity")
    assert activity.status_code == 200
    assert {item["kind"] for item in activity.json()} >= {
        "knowledge_created",
        "question_created",
        "answer_created",
        "question_resolved",
        "task_need_added",
        "task_need_satisfied",
    }
    assert all(item["knowledge_title"] == "Timeline entry" for item in activity.json())
    assert client.get("/v1/project/2/knowledge/activity").status_code == 404


def test_selection_permissions_other_projects_and_removed_executors(knowledge_api):
    client, actor, engine = knowledge_api
    create_question(client)
    entry_id = client.get("/v1/project/1/knowledge").json()[0]["id"]
    selection = {"knowledge_ids": [entry_id]}
    for user_id, task_id, status in [
        (2, 1, 403),
        (4, 2, 404),
        (4, 4, 404),
        (6, 1, 404),
    ]:
        actor["id"] = user_id
        assert (
            client.put(f"/v1/task/{task_id}/knowledge", json=selection).status_code
            == status
        )
    actor["id"] = 1
    assert client.put("/v1/task/3/knowledge", json=selection).status_code == 404
    actor["id"] = 4
    assert (
        client.put(
            "/v1/task/1/knowledge", json={"knowledge_ids": [entry_id, entry_id]}
        ).status_code
        == 422
    )
    assert client.put("/v1/task/1/knowledge", json=selection).status_code == 204
    assert client.get("/v1/knowledge/notifications").json() == []
    assert client.get("/v1/tenant/knowledge-settings").status_code == 403
    assert (
        client.put(
            "/v1/tenant/knowledge-settings", json={"knowledge_risk_threshold": 2}
        ).status_code
        == 403
    )
    with Session(engine) as session:
        assignment = session.query(Executor).filter_by(task_id=1, user_id=4).one()
        assignment.removed = True
        session.commit()
    actor["id"] = 1
    assert client.get("/v1/task/1").json()["missing_knowledge_count"] == 0
    assert client.get("/v1/knowledge/notifications").json() == []
    for threshold in [0, -1, 201, 1.5, True]:
        assert (
            client.put(
                "/v1/tenant/knowledge-settings",
                json={"knowledge_risk_threshold": threshold},
            ).status_code
            == 422
        )
    assert (
        client.put(
            "/v1/tenant/knowledge-settings",
            json={"knowledge_risk_threshold": 2, "timezone": "Not/A-Timezone"},
        ).status_code
        == 422
    )
    actor["id"] = 4
    assert client.get("/v1/task/1/knowledge").status_code == 404


def test_knowledge_without_questions_counts_as_missing(knowledge_api):
    client, actor, _ = knowledge_api
    actor["id"] = 4
    entry = client.post(
        "/v1/project/1/knowledge",
        json={"title": "Unknown", "description": "No questions yet"},
    ).json()
    assert (
        client.put(
            "/v1/task/1/knowledge", json={"knowledge_ids": [entry["id"]]}
        ).status_code
        == 204
    )
    assert client.get("/v1/task/1").json()["missing_knowledge_count"] == 1
    assert (
        client.put("/v1/task/1/knowledge", json={"knowledge_ids": []}).status_code
        == 204
    )
    assert client.get("/v1/task/1").json()["missing_knowledge_count"] == 0


def test_author_personal_views_and_access_scoped_task_links(knowledge_api):
    client, actor, _ = knowledge_api
    actor["id"] = 4
    create_question(client)
    entry = client.get("/v1/project/1/knowledge").json()[0]
    assert entry["creator"] == {"name": "User 4", "role": "TEAM"}
    assert entry["viewed"] is False and entry["task_ids"] == [1]
    endpoint = f"/v1/project/1/knowledge/{entry['id']}/view"
    assert client.post(endpoint).status_code == 204
    assert client.post(endpoint).status_code == 204
    assert client.get("/v1/project/1/knowledge").json()[0]["viewed"] is True
    actor["id"] = 1
    assert client.get("/v1/project/1/knowledge").json()[0]["viewed"] is False
    assert client.post(endpoint).status_code == 204
    actor["id"] = 6
    assert client.post(endpoint).status_code == 404
    actor["id"] = 1
    assert client.post(f"/v1/project/2/knowledge/{entry['id']}/view").status_code == 404
    assert client.get("/v1/project/2/knowledge").json() == []


def test_linked_tasks_exclude_tasks_the_executor_cannot_access(knowledge_api):
    client, actor, _ = knowledge_api
    create_question(client)
    entry_id = client.get("/v1/project/1/knowledge").json()[0]["id"]
    assert (
        client.put(
            "/v1/task/2/knowledge", json={"knowledge_ids": [entry_id]}
        ).status_code
        == 204
    )
    assert client.get("/v1/project/1/knowledge").json()[0]["task_ids"] == [1, 2]
    actor["id"] = 4
    assert client.get("/v1/project/1/knowledge").json()[0]["task_ids"] == [1]
    actor["id"] = 1
    assert client.get("/v1/project/1/knowledge").json()[0]["creator"] == {
        "name": "User 1",
        "role": "OWNER",
    }


def test_durable_knowledge_events_and_executor_updates(knowledge_api):
    client, actor, _ = knowledge_api
    actor["id"] = 4
    question_id = create_question(client)
    entry_id = client.get("/v1/project/1/knowledge").json()[0]["id"]
    assert (
        client.put(
            "/v1/task/1/knowledge", json={"knowledge_ids": [entry_id]}
        ).status_code
        == 204
    )
    assert client.post(f"/v1/project/1/knowledge/{entry_id}/view").status_code == 204
    actor["id"] = 1
    events = client.get("/v1/knowledge/events").json()
    assert {item["kind"] for item in events} == {
        "knowledge_created",
        "question_created",
    }
    assert all(item["actor_name"] == "User 4" for item in events)
    assert (
        client.post(f"/v1/knowledge/events/{events[0]['id']}/read").status_code == 204
    )
    assert len(client.get("/v1/knowledge/events").json()) == 1
    assert (
        client.put(
            f"/v1/project/1/knowledge/{entry_id}",
            json={"title": "Updated", "description": "Clarified"},
        ).status_code
        == 204
    )
    actor["id"] = 4
    assert client.get("/v1/project/1/knowledge").json()[0]["viewed"] is False
    events = client.get("/v1/knowledge/events").json()
    assert len(events) == 1 and events[0]["kind"] == "knowledge_updated"
    actor["id"] = 5
    assert client.get("/v1/knowledge/events").json() == []
    assert (
        client.post(f"/v1/knowledge/events/{events[0]['id']}/read").status_code == 404
    )
    assert (
        client.put(
            f"/v1/project/1/knowledge/{entry_id}",
            json={"title": "Hijack", "description": "No"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/v1/task/1/knowledge", json={"knowledge_ids": [entry_id]}
        ).status_code
        == 204
    )
    actor["id"] = 1
    assert (
        client.post(
            f"/v1/project/1/knowledge/questions/{question_id}/resolve",
            json={"reason": "Explained"},
        ).status_code
        == 204
    )
    events = client.get("/v1/knowledge/events").json()
    resolved = next(item for item in events if item["kind"] == "question_resolved")
    assert resolved["executor_name"] == "User 4"
    actor["id"] = 5
    assert client.get("/v1/knowledge/events").json()[0]["kind"] == "knowledge_updated"
    actor["id"] = 4
    assert len(client.get("/v1/knowledge/events").json()) == 2
    assert client.post(f"/v1/project/1/knowledge/{entry_id}/view").status_code == 204
    assert client.get("/v1/knowledge/events").json() == []
    actor["id"] = 6
    assert client.get("/v1/knowledge/events").json() == []
    assert client.post(f"/v1/knowledge/events/{resolved['id']}/read").status_code == 404
    actor["id"] = 2
    assert client.get("/v1/knowledge/events").json() == []
    assert (
        client.put(
            f"/v1/project/1/knowledge/{entry_id}",
            json={"title": "Client edit", "description": "No"},
        ).status_code
        == 403
    )


def test_noop_updates_and_revoked_access_do_not_expose_events(knowledge_api):
    client, actor, engine = knowledge_api
    actor["id"] = 4
    create_question(client)
    entry_id = client.get("/v1/project/1/knowledge").json()[0]["id"]
    actor["id"] = 1
    payload = {"title": "Changed", "description": "Details"}
    endpoint = f"/v1/project/1/knowledge/{entry_id}"
    assert client.put(endpoint, json=payload).status_code == 204
    assert client.put(endpoint, json=payload).status_code == 204
    actor["id"] = 4
    events = client.get("/v1/knowledge/events").json()
    assert len(events) == 1
    with Session(engine) as session:
        assignment = session.query(Executor).filter_by(task_id=1, user_id=4).one()
        assignment.removed = True
        session.commit()
    assert client.get("/v1/knowledge/events").json() == []
    assert (
        client.post(f"/v1/knowledge/events/{events[0]['id']}/read").status_code == 404
    )
    assert client.put(endpoint, json=payload).status_code == 404


def test_executor_links_own_tasks_from_knowledge(knowledge_api):
    client, actor, _ = knowledge_api
    actor["id"] = 4
    create_question(client)
    knowledge_id = client.get("/v1/project/1/knowledge").json()[0]["id"]
    endpoint = f"/v1/project/1/knowledge/{knowledge_id}/tasks"
    assert [item["id"] for item in client.get(endpoint).json()] == [1]
    assert client.put(endpoint, json={"task_ids": [1]}).status_code == 204
    assert client.get(endpoint).json()[0]["linked"] is True
    assert client.get("/v1/task/1/knowledge").json()["knowledge_ids"] == [knowledge_id]
    for task_ids in [[2], [3], [4], [999]]:
        assert client.put(endpoint, json={"task_ids": task_ids}).status_code == 404
    assert client.put(endpoint, json={"task_ids": [1, 1]}).status_code == 422
    actor["id"] = 5
    assert client.put(endpoint, json={"task_ids": [1]}).status_code == 204
    actor["id"] = 4
    assert client.put(endpoint, json={"task_ids": []}).status_code == 204
    assert client.get("/v1/task/1/knowledge").json()["knowledge_ids"] == []
    actor["id"] = 5
    assert client.get("/v1/task/1/knowledge").json()["knowledge_ids"] == [knowledge_id]
    actor["id"] = 2
    assert client.put(endpoint, json={"task_ids": []}).status_code == 403
    actor["id"] = 6
    assert client.get(endpoint).status_code == 404


def test_owner_question_answer_requires_explicit_resolution(knowledge_api):
    client, actor, _ = knowledge_api
    question_id = create_question(client)
    knowledge_id = client.get("/v1/project/1/knowledge").json()[0]["id"]
    actor["id"] = 4
    assert (
        client.put(
            "/v1/task/1/knowledge", json={"knowledge_ids": [knowledge_id]}
        ).status_code
        == 204
    )
    answer = client.post(
        f"/v1/project/1/knowledge/questions/{question_id}/answers",
        json={"text": "Confirmed"},
    )
    assert answer.status_code == 201
    question = client.get("/v1/project/1/knowledge").json()[0]["questions"][0]
    assert question["created_by"] == 1 and question["resolved"] is False
    assert client.get("/v1/task/1").json()["missing_knowledge_count"] == 1
    actor["id"] = 1
    assert (
        client.post(
            f"/v1/project/1/knowledge/questions/{question_id}/resolve",
            json={"accepted_answer_id": answer.json()["id"]},
        ).status_code
        == 204
    )
    assert client.get("/v1/task/1").json()["missing_knowledge_count"] == 0
