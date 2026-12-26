from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.overtime.schema import (
    OvertimeMember,
    OvertimeStatistics,
    ProjectOvertimeRule,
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
    """Aggregate daily overtime hours and tariff-adjusted cost by assignment."""
    totals = defaultdict(lambda: (Decimal(0), Decimal(0)))
    for row in calculate_daily_overtime(entries):
        assignment = row["assignment_id"]
        previous_hours, previous_cost = totals[assignment]
        totals[assignment] = (
            previous_hours + row["overtime_hours"],
            previous_cost + row["overtime_cost"],
        )
    return dict(totals)


def apply_project_overtime_rule(
    entry: dict, rule: ProjectOvertimeRule | None
) -> dict:
    """Attach the specialist coefficient rule to an entry.

    Only a rule saved for the entry's specialist applies; entries without a
    personal rule keep the base assignment rate.
    """
    if rule is None:
        return entry
    selected = next(
        (
            specialist
            for specialist in rule.specialists
            if specialist.user_id == entry.get("user_id")
        ),
        None,
    )
    if selected is None:
        return entry
    return {
        **entry,
        "overtime_threshold_hours": selected.threshold_hours,
        "overtime_first_hours_coefficient": selected.first_hours_coefficient,
        "overtime_subsequent_hours_coefficient": selected.subsequent_hours_coefficient,
        "overtime_application_order": selected.application_order,
    }


def _overtime_cost(
    hours: Decimal, entry: dict, accumulated_task_overtime: Decimal
) -> Decimal:
    rate = Decimal(entry.get("hourly_rate") or 0)
    threshold = entry.get("overtime_threshold_hours")
    if threshold is None:
        return (hours * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    threshold = Decimal(threshold)
    k1 = Decimal(entry.get("overtime_first_hours_coefficient") or 1)
    k2 = Decimal(entry.get("overtime_subsequent_hours_coefficient") or 1)
    first_hours = min(hours, max(Decimal(0), threshold - accumulated_task_overtime))
    later_hours = max(Decimal(0), hours - first_hours)
    return (rate * (first_hours * k1 + later_hours * k2)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def calculate_daily_overtime(entries: list[dict]) -> list[dict]:
    """Return deterministic per-assignment local-day totals for persistence."""
    segments = [segment for entry in entries for segment in _entry_segments(entry)]
    daily = defaultdict(Decimal)
    task_overtime = defaultdict(Decimal)
    rows = {}
    for start, _, end, entry in sorted(segments, key=lambda value: (value[0], value[1])):
        key = (entry["user_id"], start.date())
        overtime, hours = _segment_overtime(start, end, entry, daily)
        daily[key] += hours
        # "daily" resets the threshold each local day; "cumulative" keeps it for the task.
        application_order = entry.get("overtime_application_order") or "daily"
        period = start.date() if application_order == "daily" else None
        tariff_key = (
            entry["user_id"],
            entry["task_id"],
            application_order,
            period,
        )
        row_key = (entry["assignment_id"], start.date())
        schedule = WorkSchedule.model_validate(entry["work_schedule"])
        planned = schedule.daily_hours
        if schedule.strategy == "interval":
            shift_end = datetime.combine(start.date(), schedule.end)
            shift_start = datetime.combine(start.date(), schedule.start)
            if shift_end <= shift_start:
                shift_end += timedelta(days=1)
            planned = Decimal(str((shift_end - shift_start).total_seconds())) / Decimal(3600)
        row = rows.setdefault(
            row_key,
            {
                "assignment_id": entry["assignment_id"],
                "user_id": entry["user_id"],
                "project_id": entry.get("project_id"),
                "task_id": entry["task_id"],
                "tenant_id": entry["tenant_id"],
                "work_hours_id": entry["work_hours_id"],
                "work_date": start.date(),
                "planned_hours": planned,
                "actual_hours": Decimal(0),
                "overtime_hours": Decimal(0),
                "overtime_cost": Decimal(0),
                "is_actual": True,
            },
        )
        row["actual_hours"] += hours
        row["overtime_hours"] += overtime
        row["overtime_cost"] += _overtime_cost(
            overtime, entry, task_overtime[tariff_key]
        )
        task_overtime[tariff_key] += overtime
    return list(rows.values())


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
    await repo.replace_work_overtimes(
        tenant_id, user_id, calculate_daily_overtime(entries)
    )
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
