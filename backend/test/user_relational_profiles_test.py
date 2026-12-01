from asyncio import run
from decimal import Decimal
from unittest.mock import AsyncMock

from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from app.executor.models import Executor
from app.task.repository import TaskRepository
from app.user.models import User, UserQualification, UserWorkSchedule
from test.task_executor_access_test import api  # noqa: F401


def test_user_profiles_persist_replace_and_clear(api):  # noqa: F811
    _, _, engine = api
    with Session(engine) as session:
        user = session.get(User, 4)
        user.qualifications = [
            {"role": "Backend", "level": 4},
            {"role": "QA", "level": 2},
        ]
        user.work_schedule = {"strategy": "daily_norm", "daily_hours": "6.25"}
        session.commit()
    with Session(engine) as session:
        user = session.get(User, 4)
        assert user.qualifications == [
            {"role": "Backend", "level": 4},
            {"role": "QA", "level": 2},
        ]
        schedule = session.get(UserWorkSchedule, 4)
        assert schedule.daily_hours == Decimal("6.25")
        assert user.work_schedule["start"] == "09:00:00"
        user.qualifications = [{"role": "Backend", "level": 5}]
        user.work_schedule = {"strategy": "interval", "start": "22:00", "end": "06:00"}
        session.commit()
    with Session(engine) as session:
        user = session.get(User, 4)
        assert user.qualifications == [{"role": "Backend", "level": 5}]
        assert user.work_schedule["end"] == "06:00:00"
        user.qualifications = []
        user.work_schedule = None
        session.commit()
        assert session.scalars(select(UserQualification)).all() == []
        assert session.get(UserWorkSchedule, 4) is None


def test_assignee_query_does_not_compare_user_json(api):  # noqa: F811
    _, _, engine = api
    with Session(engine) as session:
        user = session.get(User, 1)
        db = AsyncMock()
        db.scalars.return_value = []
        run(TaskRepository(db).get_filter_assignees(user))
        sql = str(db.scalars.call_args.args[0].compile(dialect=postgresql.dialect()))
        assert "SELECT DISTINCT" not in sql
        assert "EXISTS" in sql
        assert "qualifications" not in User.__table__.c
        assert "work_schedule" not in User.__table__.c


def test_assignee_filter_returns_each_user_once_after_status_change(api):  # noqa: F811
    client, _, engine = api
    with Session(engine) as session:
        session.add(
            Executor(
                user_id=4,
                task_id=5,
                tenant_id=1,
                role_in_task="executor",
                is_active=True,
                removed=False,
                hours=0,
            )
        )
        session.commit()
    task = client.get("/v1/task/1").json()
    response = client.patch(
        "/v1/task/1/status",
        json={"version": task["version"], "status": "DONE"},
    )
    assert response.status_code == 200
    response = client.get("/v1/task/filters/assignees")
    assert response.status_code == 200
    assert [item["user_id"] for item in response.json()] == [4, 5]
