from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from app.overtime.schema import (
    OvertimeMember,
    OvertimeStatistics,
    ProjectOvertimeWarning,
    WorkSchedule,
)

type OvertimeTotals = dict[int, tuple[Decimal, Decimal]]

def _entry_segments(entry: dict) -> list[tuple[datetime, int, datetime, dict]]:
    local_started_at = entry.get("local_started_at")
    if not local_started_at:
        return []
    start = datetime.fromisoformat(local_started_at)
    segments = []
    end = start + timedelta(hours=float(Decimal(entry["hours"])))
    while start < end:
        boundary = datetime.combine(start.date() + timedelta(days=1), time())
        stop = min(end, boundary)
        segments.append((start, entry["id"], stop, entry))
        start = stop
    return segments


def _regular_seconds(start: datetime, end: datetime, schedule: WorkSchedule) -> float:
    regular_seconds = 0.0
    for offset in (-1, 0):
        day = start.date() + timedelta(days=offset)
        shift_start = datetime.combine(day, schedule.start)
        shift_end = datetime.combine(day, schedule.end)
        if shift_end <= shift_start:
            shift_end += timedelta(days=1)
        overlap_start = max(start, shift_start)
        overlap_end = min(end, shift_end)
        regular_seconds += max(0, (overlap_end - overlap_start).total_seconds())
    return regular_seconds


def _daily_norm_overtime(daily_hours: Decimal, hours: Decimal, norm: Decimal) -> Decimal:
    return max(Decimal(0), daily_hours + hours - norm) - max(
        Decimal(0), daily_hours - norm
    )


def _segment_overtime(start, end, entry, daily) -> tuple[Decimal, Decimal]:
    schedule = WorkSchedule.model_validate(entry["work_schedule"])
    hours = Decimal(str((end - start).total_seconds())) / Decimal(3600)
    key = (entry["user_id"], start.date())
    if schedule.strategy == "daily_norm":
        overtime = _daily_norm_overtime(daily[key], hours, schedule.daily_hours)
    else:
        regular = Decimal(str(_regular_seconds(start, end, schedule))) / Decimal(3600)
        overtime = hours - regular
    return overtime, hours


def calculate_overtime(entries: list[dict]) -> OvertimeTotals:
    """Allocate overtime by local work date across tasks, returning hours and cost per assignment.

    Entries without a local start are intentionally excluded. Daily limits count all
    recorded work, including work on assignments outside the displayed project.
    """
    segments = [segment for entry in entries for segment in _entry_segments(entry)]
    daily = defaultdict(Decimal)
    totals = defaultdict(lambda: (Decimal(0), Decimal(0)))
    for start, _, end, entry in sorted(segments, key=lambda s: (s[0], s[1])):
        key = (entry["user_id"], start.date())
        overtime, hours = _segment_overtime(start, end, entry, daily)
        daily[key] += hours
        assignment = entry["assignment_id"]
        previous_hours, previous_cost = totals[assignment]
        totals[assignment] = (
            previous_hours + overtime,
            previous_cost + overtime * Decimal(entry.get("hourly_rate") or 0),
        )
    return dict(totals)


def summarize_overtime(assignments: list, entries: list[dict]) -> OvertimeStatistics:
    """Summarize current assignments; an assignment counts at most once in the indicator."""
    totals = calculate_overtime(entries)
    members = {}
    count = 0
    for assignment in assignments:
        member = members.setdefault(
            assignment.user_id,
            OvertimeMember(
                user_id=assignment.user_id,
                name=assignment.user.name,
                hours=Decimal(0),
                cost=Decimal(0),
                assignments=0,
            ),
        )
        hours, cost = totals.get(assignment.id, (Decimal(0), Decimal(0)))
        member.hours += hours
        member.cost += cost
        if hours > 0:
            count += _record_overtime_assignment(member, assignment)
    for member in members.values():
        member.task_ids = sorted(set(member.task_ids))
        member.hours = member.hours.quantize(Decimal("0.01"))
        member.cost = member.cost.quantize(Decimal("0.01"))
    return OvertimeStatistics(
        members=sorted(
            members.values(), key=lambda member: (member.name, member.user_id)
        ),
        assignments=count,
        participants=len(members),
        indicator=(Decimal(count) / len(members)).quantize(Decimal("0.01"))
        if members
        else Decimal(0),
    )


def _record_overtime_assignment(member: OvertimeMember, assignment) -> int:
    member.assignments += 1
    member.task_ids.append(assignment.task_id)
    return 1


async def mark_overtime_estimates(
    repo, user_id: int, tenant_id: int, actor_id: int
) -> None:
    """Mark affected current tasks, including later entries displaced by a backdated correction."""
    entries = await repo.get_work_entries(tenant_id, user_id)
    totals = calculate_overtime(entries)
    for assignment in await repo.get_work_assignments(tenant_id, user_id):
        hours, _ = totals.get(assignment.id, (Decimal(0), Decimal(0)))
        if hours > 0:
            await repo.record_overtime_estimation(
                assignment.task_id, tenant_id, actor_id, user_id, hours
            )


def project_overtime_warnings(
    assignments: list, entries: list[dict]
) -> list[ProjectOvertimeWarning]:
    """Aggregate visible current assignments into one live warning per project above zero hours."""
    totals = calculate_overtime(entries)
    warnings = {}
    for assignment in assignments:
        project = assignment.task.project
        hours, cost = totals.get(assignment.id, (Decimal(0), Decimal(0)))
        if project is None or hours <= 0:
            continue
        warning = warnings.setdefault(
            project.id,
            ProjectOvertimeWarning(
                project_id=project.id,
                project_name=project.name,
                hours=Decimal(0),
                cost=Decimal(0),
            ),
        )
        warning.hours += hours
        warning.cost += cost
        warning.task_ids.append(assignment.task_id)
    for warning in warnings.values():
        warning.hours = warning.hours.quantize(Decimal("0.01"))
        warning.cost = warning.cost.quantize(Decimal("0.01"))
        warning.task_ids = sorted(set(warning.task_ids))
    return sorted(warnings.values(), key=lambda warning: warning.project_id)
