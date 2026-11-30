from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from app.overtime.schema import OvertimeMember, OvertimeStatistics, WorkSchedule


def calculate_overtime(entries: list[dict]) -> dict[int, tuple[Decimal, Decimal]]:
    """Allocate overtime by local work date across tasks, returning hours and cost per assignment.

    Entries without a local start are intentionally excluded. Daily limits count all
    recorded work, including work on assignments outside the displayed project.
    """
    segments = []
    for entry in entries:
        if not entry.get("local_started_at"):
            continue
        start = datetime.fromisoformat(entry["local_started_at"])
        end = start + timedelta(hours=float(Decimal(entry["hours"])))
        while start < end:
            boundary = datetime.combine(start.date() + timedelta(days=1), time())
            stop = min(end, boundary)
            segments.append((start, entry["id"], stop, entry))
            start = stop
    daily = defaultdict(Decimal)
    totals = defaultdict(lambda: (Decimal(0), Decimal(0)))
    for start, _, end, entry in sorted(segments, key=lambda s: (s[0], s[1])):
        schedule = WorkSchedule.model_validate(entry["work_schedule"])
        hours = Decimal(str((end - start).total_seconds())) / Decimal(3600)
        key = (entry["user_id"], start.date())
        if schedule.strategy == "daily_norm":
            overtime = max(Decimal(0), daily[key] + hours - schedule.daily_hours) - max(
                Decimal(0), daily[key] - schedule.daily_hours
            )
        else:
            regular_seconds = 0.0
            # An overnight shift can start on the preceding local date.
            for offset in (-1, 0):
                day = start.date() + timedelta(days=offset)
                shift_start = datetime.combine(day, schedule.start)
                shift_end = datetime.combine(day, schedule.end)
                if shift_end <= shift_start:
                    shift_end += timedelta(days=1)
                regular_seconds += max(
                    0, (min(end, shift_end) - max(start, shift_start)).total_seconds()
                )
            overtime = hours - Decimal(str(regular_seconds)) / Decimal(3600)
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
            member.assignments += 1
            count += 1
    for member in members.values():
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
