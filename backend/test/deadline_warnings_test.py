from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.task.deadline_warnings import planned_hours_warning


@pytest.mark.parametrize(
    ("planned", "actual", "available", "warn"),
    [
        (10, 2, 7, True),
        (10, 2, 8, False),
        (10, 2, 9, False),
        (10, 10, -1, False),
        (10, 12, 1, False),
        (1, 0, -1, True),
        (0.5, 0, 0.25, True),
    ],
)
def test_remaining_hours_boundaries(planned, actual, available, warn):
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    row = {
        "task_id": 1,
        "title": "Task",
        "due_date": now + timedelta(hours=available),
        "estimated_hours": Decimal(str(planned)),
        "actual_hours": Decimal(str(actual)),
    }
    warning = planned_hours_warning(row, now)
    assert (warning is not None) == warn
    if warning is not None:
        assert warning.expected_finish == now + timedelta(hours=planned - actual)
        assert warning.available_hours >= 0


@pytest.mark.parametrize("naive", [True, False])
def test_deadline_timezone_normalization(naive):
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    due_date = now + timedelta(hours=1)
    if naive:
        due_date = due_date.replace(tzinfo=None)
    else:
        due_date = due_date.astimezone(timezone(timedelta(hours=3)))
    warning = planned_hours_warning(
        {
            "task_id": 1,
            "title": "Task",
            "due_date": due_date,
            "estimated_hours": Decimal(2),
            "actual_hours": Decimal(0),
        },
        now,
    )
    assert warning is not None
    assert warning.available_hours == 1
