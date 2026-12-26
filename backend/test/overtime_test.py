import asyncio
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from app.overtime.schema import ProjectOvertimeRule, WorkSchedule
from app.overtime.service import (
    apply_project_overtime_rule,
    calculate_overtime,
    mark_overtime_estimates,
    project_overtime_warnings,
    summarize_overtime,
)


def entry(local_start, hours, assignment=1, user=1, strategy="interval", **schedule):
    return {
        "id": assignment,
        "assignment_id": assignment,
        "task_id": assignment,
        "tenant_id": 1,
        "work_hours_id": 1,
        "user_id": user,
        "local_started_at": local_start,
        "hours": str(hours),
        "hourly_rate": 1000,
        "work_schedule": WorkSchedule(strategy=strategy, **schedule).model_dump(
            mode="json"
        ),
    }


@pytest.mark.parametrize(
    "start,hours,expected",
    [
        ("2026-11-30T08:00:00", 2, 1),
        ("2026-11-30T09:00:00", 9, 0),
        ("2026-11-30T17:30:00", 2, 1.5),
        ("2026-11-30T23:00:00", 11, 10),
    ],
)
def test_local_interval_including_midnight(start, hours, expected):
    result = calculate_overtime([entry(start, hours)])
    assert result[1] == (Decimal(str(expected)), Decimal(str(expected)) * 1000)


def test_night_shift_and_half_open_boundaries():
    result = calculate_overtime(
        [entry("2026-11-30T21:00:00", 10, start="22:00", end="06:00")]
    )
    assert result[1] == (Decimal(2), Decimal(2000))


def test_daily_norm_counts_other_tasks_and_resets_at_local_midnight():
    entries = [
        entry("2026-11-30T09:00:00", 6, strategy="daily_norm"),
        entry("2026-11-30T16:00:00", 4, assignment=2, strategy="daily_norm"),
        entry("2026-12-01T09:00:00", 8, assignment=3, strategy="daily_norm"),
        entry("2026-11-30T09:00:00", 8, assignment=4, user=2, strategy="daily_norm"),
    ]
    result = calculate_overtime(list(reversed(entries)))
    assert result[1][0] == result[3][0] == result[4][0] == 0
    assert result[2] == (Decimal(2), Decimal(2000))


def test_daily_norm_splits_a_single_entry_at_midnight():
    entries = [
        entry("2026-11-30T16:00:00", 8, strategy="daily_norm", daily_hours=6),
        entry(
            "2026-12-01T00:00:00", 7, assignment=2, strategy="daily_norm", daily_hours=6
        ),
    ]
    assert calculate_overtime(entries) == {
        1: (Decimal(2), Decimal(2000)),
        2: (Decimal(1), Decimal(1000)),
    }


def specialist_rule(user_id=1, order="daily"):
    return ProjectOvertimeRule.model_validate(
        {
            "specialists": [
                {
                    "user_id": user_id,
                    "threshold_hours": 2,
                    "first_hours_coefficient": "1.5",
                    "subsequent_hours_coefficient": "2",
                    "application_order": order,
                }
            ]
        }
    )


def rule_entry(local_start, hours, order="daily"):
    return apply_project_overtime_rule(
        entry(local_start, hours), specialist_rule(order=order)
    )


def test_specialist_coefficients_reset_daily_by_default():
    entries = [
        rule_entry("2026-11-30T19:00:00", 3),
        rule_entry("2026-12-01T19:00:00", 3),
    ]
    assert calculate_overtime(entries)[1] == (Decimal(6), Decimal(10000))


def test_cumulative_order_applies_threshold_across_days_of_the_task():
    entries = [
        rule_entry("2026-11-30T19:00:00", 3, "cumulative"),
        rule_entry("2026-12-01T19:00:00", 3, "cumulative"),
    ]
    assert calculate_overtime(entries)[1] == (Decimal(6), Decimal(11000))


def test_coefficients_apply_only_to_specialist_with_saved_rule():
    row = entry("2026-11-30T19:00:00", 3)
    assert apply_project_overtime_rule(row, None) is row
    assert calculate_overtime([row])[1] == (Decimal(3), Decimal(3000))
    rule = specialist_rule(user_id=2)
    assert apply_project_overtime_rule(row, rule) is row
    applied = apply_project_overtime_rule(
        entry("2026-11-30T19:00:00", 3, assignment=2, user=2), rule
    )
    assert applied["overtime_threshold_hours"] == Decimal(2)
    assert applied["overtime_first_hours_coefficient"] == Decimal("1.5")
    assert applied["overtime_subsequent_hours_coefficient"] == Decimal(2)
    assert applied["overtime_application_order"] == "daily"
    assert calculate_overtime([applied])[2] == (Decimal(3), Decimal(5000))


def test_specialist_rule_does_not_affect_other_users():
    rule = ProjectOvertimeRule.model_validate(
        {
            "specialists": [
                {
                    "user_id": 2,
                    "threshold_hours": 1,
                    "first_hours_coefficient": "3",
                    "subsequent_hours_coefficient": "4",
                    "application_order": "daily",
                }
            ]
        }
    )
    default_entry = apply_project_overtime_rule(
        entry("2026-11-30T19:00:00", 3, user=1), rule
    )
    override_entry = apply_project_overtime_rule(
        entry("2026-11-30T19:00:00", 3, assignment=2, user=2), rule
    )
    assert default_entry == entry("2026-11-30T19:00:00", 3, user=1)
    assert override_entry["overtime_threshold_hours"] == Decimal(1)
    assert override_entry["overtime_first_hours_coefficient"] == Decimal(3)
    assert override_entry["overtime_subsequent_hours_coefficient"] == Decimal(4)
    assert override_entry["overtime_application_order"] == "daily"
    assert calculate_overtime([default_entry, override_entry]) == {
        1: (Decimal(3), Decimal(3000)),
        2: (Decimal(3), Decimal(11000)),
    }


def test_correction_reallocates_daily_overtime_and_uses_recorded_rate():
    entries = [
        entry("2026-11-30T09:00:00", 6, strategy="daily_norm"),
        entry("2026-11-30T16:00:00", 4, assignment=2, strategy="daily_norm"),
    ]
    entries[1]["hourly_rate"] = 1500
    assert calculate_overtime(entries)[2][1] == 3000
    entries[0]["hours"] = "3"
    assert calculate_overtime(entries)[2][0] == 0


def test_indicator_uses_unique_current_members_and_counts_assignment_once():
    assignments = [
        SimpleNamespace(
            id=i, task_id=i + 10, user_id=user, user=SimpleNamespace(name=str(user))
        )
        for i, user in [(1, 1), (2, 1), (3, 2)]
    ]
    entries = [
        entry("2026-11-30T19:00:00", 2),
        entry("2026-12-01T19:00:00", 1),
        entry("2026-11-30T19:00:00", 2, assignment=2),
        entry("2026-11-30T19:00:00", 10, assignment=99, user=99),
        {"hours": "100", "user_id": 1},
    ]
    result = summarize_overtime(assignments, entries)
    assert result.assignments == 2
    assert result.participants == 2
    assert result.indicator == 1
    assert result.members[0].hours == 5
    assert result.members[0].cost == 5000
    assert result.members[0].task_ids == [11, 12]
    assert result.members[1].task_ids == []
    assert summarize_overtime([], []).indicator == 0


@pytest.mark.parametrize(
    "settings",
    [
        {"start": "09:00+03:00"},
        {"start": "09:00:01"},
        {"start": "09:00", "end": "09:00"},
        {"daily_hours": 0},
        {"daily_hours": 25},
    ],
)
def test_reject_invalid_schedule(settings):
    with pytest.raises(ValidationError):
        WorkSchedule(**settings)


def test_accepts_moscow_iana_timezone():
    schedule = WorkSchedule(timezone="Europe/Moscow", strategy="daily_norm")
    assert schedule.timezone == "Europe/Moscow"


def test_backdated_entry_marks_the_later_task_exceeding_daily_norm():
    repo = SimpleNamespace(
        get_work_entries=AsyncMock(
            return_value=[
                entry("2026-11-30T09:00:00", 6, strategy="daily_norm"),
                entry("2026-11-30T16:00:00", 4, assignment=2, strategy="daily_norm"),
            ]
        ),
        get_work_assignments=AsyncMock(
            return_value=[
                SimpleNamespace(id=1, task_id=11),
                SimpleNamespace(id=2, task_id=12),
            ]
        ),
        record_overtime_estimation=AsyncMock(),
        replace_work_overtimes=AsyncMock(),
    )
    asyncio.run(mark_overtime_estimates(repo, 1, 3, 7))
    repo.get_work_entries.assert_awaited_once_with(3, 1)
    repo.record_overtime_estimation.assert_awaited_once_with(12, 3, 7, 1, Decimal(2))


def test_project_notifications_sum_current_assignments_and_deduplicate_tasks():
    project = SimpleNamespace(id=1, name="Project")
    assignments = [
        SimpleNamespace(id=i, task_id=11, task=SimpleNamespace(project=project))
        for i in [1, 2]
    ]
    assignments.append(
        SimpleNamespace(
            id=3,
            task_id=12,
            task=SimpleNamespace(project=SimpleNamespace(id=2, name="Zero")),
        )
    )
    assignments.append(
        SimpleNamespace(id=4, task_id=13, task=SimpleNamespace(project=None))
    )
    entries = [
        entry("2026-11-30T19:00:00", 2),
        entry("2026-11-30T20:00:00", 1, assignment=2, user=2),
        entry("2026-11-30T10:00:00", 1, assignment=3),
        entry("2026-11-30T20:00:00", 10, assignment=4),
    ]
    warnings = project_overtime_warnings(assignments, entries)
    assert len(warnings) == 1
    assert warnings[0].project_id == 1
    assert warnings[0].hours == 3
    assert warnings[0].cost == 3000
    assert warnings[0].task_ids == [11]
    assert project_overtime_warnings(assignments, []) == []
