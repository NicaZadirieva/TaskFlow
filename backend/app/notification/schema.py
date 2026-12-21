from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None
    notification_type: str
    title: str
    payload: dict[str, Any] | None
    status: str
    view_at: datetime | None
    sent_at: datetime | None
    created_at: datetime
    resolved_at: datetime | None
