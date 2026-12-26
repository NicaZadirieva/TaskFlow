from datetime import time
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _is_local_minute_time(value: time) -> bool:
    return value.tzinfo is None and value.second == 0 and value.microsecond == 0


class WorkSchedule(BaseModel):
    strategy: Literal["interval", "daily_norm"] = "interval"
    start: time = time(9)
    end: time = time(18)
    daily_hours: Decimal = Field(default=Decimal(8), gt=0, le=24, decimal_places=2)
    timezone: str | None = None
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_interval(self) -> "WorkSchedule":
        """Require minute precision and local wall times; allow overnight shifts."""
        if not all(_is_local_minute_time(value) for value in (self.start, self.end)):
            raise ValueError("Working hours must be local times with minute precision")
        if self.start == self.end:
            raise ValueError("Working interval must have different start and end")
        if self.timezone is not None:
            try:
                ZoneInfo(self.timezone)
            except ZoneInfoNotFoundError as exc:
                raise ValueError("Timezone must be a valid IANA timezone") from exc
        return self


class AssignmentScheduleRequest(BaseModel):
    assignment_id: int | None = None
    task_id: int
    user_id: int
    work_schedule: WorkSchedule | None = None


class ProjectOvertimeSpecialistRule(BaseModel):
    user_id: int = Field(gt=0)
    threshold_hours: Decimal = Field(
        default=Decimal(0), ge=0, max_digits=8, decimal_places=2
    )
    first_hours_coefficient: Decimal = Field(
        default=Decimal(1), gt=0, max_digits=8, decimal_places=4
    )
    subsequent_hours_coefficient: Decimal = Field(
        default=Decimal(1), gt=0, max_digits=8, decimal_places=4
    )
    application_order: Literal["daily", "cumulative"] = "daily"
    model_config = ConfigDict(extra="forbid")


class ProjectOvertimeRule(BaseModel):
    specialists: list[ProjectOvertimeSpecialistRule] = Field(default_factory=list)
    model_config = ConfigDict(extra="forbid")

    @field_validator("specialists")
    @classmethod
    def unique_specialists(
        cls, value: list[ProjectOvertimeSpecialistRule]
    ) -> list[ProjectOvertimeSpecialistRule]:
        """Reject ambiguous rules for the same specialist."""
        if len({entry.user_id for entry in value}) != len(value):
            raise ValueError("Each specialist must be unique")
        return value

    @classmethod
    def from_settings(cls, settings: dict | None) -> "ProjectOvertimeRule | None":
        """Load specialist rules, ignoring legacy project-wide coefficient fields."""
        if not settings:
            return None
        specialists = settings.get("specialists") or []
        if not specialists:
            return None
        return cls.model_validate({"specialists": specialists})


class OvertimeMember(BaseModel):
    user_id: int
    name: str
    hours: Decimal
    cost: Decimal
    assignments: int
    task_ids: list[int] = Field(default_factory=list)


class OvertimeStatistics(BaseModel):
    members: list[OvertimeMember] = Field(default_factory=list)
    assignments: int = 0
    participants: int = 0
    indicator: Decimal = Decimal(0)


class ProjectOvertimeWarning(BaseModel):
    project_id: int
    project_name: str
    hours: Decimal
    cost: Decimal
    task_ids: list[int] = Field(default_factory=list)
