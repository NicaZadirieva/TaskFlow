from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.task.schema import TaskDeadlineWarning


def planned_hours_warning(row, now: datetime) -> TaskDeadlineWarning | None:
    """Compare remaining effort with hours until the deadline, treating naive DB dates as UTC."""
    due_date = (
        row["due_date"].replace(tzinfo=UTC)
        if row["due_date"].tzinfo is None
        else row["due_date"].astimezone(UTC)
    )
    remaining = max(Decimal(0), row["estimated_hours"] - row["actual_hours"])
    until_deadline = due_date - now
    available = max(Decimal(0), Decimal(str(until_deadline.total_seconds())) / 3600)
    if remaining <= available:
        return None
    return TaskDeadlineWarning(
        kind="planned_hours",
        task_id=row["task_id"],
        title=row["title"],
        project_id=row["project_id"],
        due_date=due_date,
        planned_hours=row["estimated_hours"],
        remaining_hours=remaining,
        available_hours=available,
        expected_finish=now + timedelta(microseconds=int(remaining * 3_600_000_000)),
    )
