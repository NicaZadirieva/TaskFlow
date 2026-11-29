from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ProposeHoursRequest(BaseModel):
    task_id: int
    version: int
    hours: Decimal = Field(ge=0, max_digits=6, decimal_places=2)
    reason: str = Field(min_length=1, max_length=10000)

    @field_validator("reason")
    @classmethod
    def nonblank_reason(cls, value: str) -> str:
        """Return a trimmed explanation, rejecting whitespace-only input."""
        if not value.strip():
            raise ValueError("Explain the proposed estimate")
        return value.strip()


class DecideHoursRequest(BaseModel):
    task_id: int
    review_id: int
    decision: Literal["accepted", "meeting"]


class HoursNotification(BaseModel):
    assignment_id: int
    task_id: int
    title: str
    description: str | None
    user_name: str
    role_in_task: str
    planned: Decimal
    proposed: Decimal | None
    reason: str | None
    status: Literal["assigned", "pending", "accepted", "meeting"]
    review_id: int | None
    version: int
    can_dispute: bool
    can_decide: bool
    project_name: str | None
    project_hours: Decimal | None
    proposed_project_hours: Decimal | None
    project_budget: Decimal | None
    proposed_project_budget: Decimal | None
