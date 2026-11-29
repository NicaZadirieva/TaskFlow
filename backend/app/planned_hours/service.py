from decimal import Decimal
from typing import Annotated

from fastapi import Depends, HTTPException

from app.planned_hours.repository import PlannedHoursRepoDeps
from app.planned_hours.schema import (
    DecideHoursRequest,
    HoursNotification,
    ProposeHoursRequest,
)
from app.task.models import TaskActivity
from app.user.models import TenantRole, User


def current_review(events, assignment):
    """Ignore reviews superseded by a changed assignment estimate or role."""
    matching = [
        event for event in events if event.details["assignment_id"] == assignment.id
    ]
    if not matching:
        return None
    event = matching[-1]
    expected = (
        event.details["hours"]
        if event.details["status"] == "accepted"
        else event.details["base"]
    )
    if Decimal(expected) != (assignment.planned or Decimal(0)):
        return None
    if event.details["role"] != assignment.role_in_task:
        return None
    return event


class PlannedHoursService:
    def __init__(self, repo: PlannedHoursRepoDeps):
        self.repo = repo

    async def notifications(self, user: User) -> list[HoursNotification]:
        """Return personal/owner review notifications; clients receive no data."""
        if user.role == TenantRole.CLIENT:
            return []
        rows = await self.repo.assignments(user)
        events = await self.repo.reviews(
            [task.id for _, task, _, _ in rows], user.tenant_id
        )
        totals = (
            await self.repo.project_totals(
                {
                    task.project_id
                    for _, task, _, _ in rows
                    if task.project_id is not None
                },
                user.tenant_id,
            )
            if user.role == TenantRole.OWNER
            else {}
        )
        result = []
        for assignment, task, name, project_name in rows:
            review = current_review(events, assignment)
            details = review.details if review else {}
            status = details.get("status", "assigned")
            planned = assignment.planned or Decimal(0)
            proposed = Decimal(details["hours"]) if review else None
            hours, budget = totals.get(task.project_id, (None, None))
            delta = (
                proposed - planned
                if proposed is not None and status != "accepted"
                else Decimal(0)
            )
            result.append(
                HoursNotification(
                    assignment_id=assignment.id,
                    task_id=task.id,
                    title=task.title,
                    description=task.description,
                    user_name=name,
                    role_in_task=assignment.role_in_task,
                    planned=planned,
                    proposed=proposed,
                    reason=details.get("reason"),
                    status=status,
                    review_id=review.id if review else None,
                    version=assignment.version,
                    can_dispute=assignment.user_id == user.id and status != "pending",
                    can_decide=user.role == TenantRole.OWNER
                    and status in ("pending", "meeting"),
                    project_name=project_name,
                    project_hours=hours,
                    project_budget=budget,
                    proposed_project_hours=hours + delta if hours is not None else None,
                    proposed_project_budget=budget
                    + delta * (assignment.hourly_rate or 0)
                    if budget is not None
                    else None,
                )
            )
        return result

    async def propose(self, assignment_id: int, dto: ProposeHoursRequest, user: User):
        """Record the assignee's proposal without changing totals; stale requests fail."""
        if user.role not in (TenantRole.OWNER, TenantRole.TEAM):
            raise HTTPException(403, "Assignee access required")
        assignment = await self.repo.assignment(
            assignment_id, dto.task_id, user.tenant_id
        )
        if assignment is None:
            raise HTTPException(404, "Active assignment not found")
        if assignment.user_id != user.id:
            raise HTTPException(403, "Cannot dispute another assignee's estimate")
        review = current_review(
            await self.repo.reviews([dto.task_id], user.tenant_id), assignment
        )
        if assignment.version != dto.version or (
            review and review.details["status"] == "pending"
        ):
            raise HTTPException(409, "Estimate has changed or is awaiting a decision")
        self.repo.session.add(
            TaskActivity(
                task_id=dto.task_id,
                tenant_id=user.tenant_id,
                actor_id=user.id,
                kind="planned_hours_review",
                details={
                    "assignment_id": assignment.id,
                    "user_id": user.id,
                    "role": assignment.role_in_task,
                    "base": str(assignment.planned or 0),
                    "hours": str(dto.hours),
                    "reason": dto.reason,
                    "status": "pending",
                },
            )
        )
        await self.repo.session.commit()

    async def decide(self, assignment_id: int, dto: DecideHoursRequest, user: User):
        """Append an owner decision, applying accepted hours atomically and once."""
        if user.role != TenantRole.OWNER:
            raise HTTPException(403, "Owner access required")
        assignment = await self.repo.assignment(
            assignment_id, dto.task_id, user.tenant_id
        )
        if assignment is None:
            raise HTTPException(404, "Active assignment not found")
        review = current_review(
            await self.repo.reviews([dto.task_id], user.tenant_id), assignment
        )
        if (
            review is None
            or review.id != dto.review_id
            or review.details["status"] not in ("pending", "meeting")
        ):
            raise HTTPException(409, "Review has changed; refresh notifications")
        if dto.decision == "meeting" and review.details["status"] == "meeting":
            raise HTTPException(409, "Meeting already requested")
        if dto.decision == "accepted":
            assignment.planned = Decimal(review.details["hours"])
        self.repo.session.add(
            TaskActivity(
                task_id=dto.task_id,
                tenant_id=user.tenant_id,
                actor_id=user.id,
                kind="planned_hours_review",
                details={**review.details, "status": dto.decision},
            )
        )
        await self.repo.session.commit()


PlannedHoursServiceDeps = Annotated[PlannedHoursService, Depends()]
