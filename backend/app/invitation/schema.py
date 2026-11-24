from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, StringConstraints


class InviteToTaskRequest(BaseModel):
    task_id: int
    email: EmailStr = Field(max_length=255)
    role_in_task: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=15)
    ]
    planned: Decimal = Field(default=Decimal(1), ge=0, max_digits=6, decimal_places=2)


class InviteToTaskResponse(BaseModel):
    status: Literal["assigned", "invited"]


class AcceptTaskInvitationRequest(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=72)
