from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.user.models import TenantRole

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _has_client_details(client_name: str | None, client_job_title: str | None) -> bool:
    return bool(client_name or client_job_title)


def _requires_client_attribution(
    is_client: bool, client_name: str | None, client_job_title: str | None
) -> bool:
    return not is_client and _has_client_details(client_name, client_job_title)


class KnowledgeIn(BaseModel):
    title: Text = Field(max_length=200)
    description: Text = Field(max_length=10000)


class QuestionIn(BaseModel):
    text: Text = Field(max_length=5000)
    task_id: int | None = Field(default=None, gt=0)


class AnswerIn(BaseModel):
    text: Text = Field(max_length=10000)
    is_client: bool = False
    client_name: Text | None = Field(default=None, max_length=200)
    client_job_title: Text | None = Field(default=None, max_length=150)

    @model_validator(mode="after")
    def validate_client(self):
        """Require attribution for externally supplied client answers."""
        if self.is_client and not self.client_name:
            raise ValueError("Client full name is required")
        if _requires_client_attribution(
            self.is_client, self.client_name, self.client_job_title
        ):
            raise ValueError("Client details require a client answer")
        return self


class ResolutionIn(BaseModel):
    reason: Text | None = Field(default=None, max_length=5000)
    accepted_answer_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def require_resolution(self):
        """Require a reason or an accepted answer before closing a question."""
        if not self.reason and self.accepted_answer_id is None:
            raise ValueError("A reason or accepted answer is required")
        return self


class AnswerOut(AnswerIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_by: int
    created_at: datetime


class QuestionOut(QuestionIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_by: int
    resolved: bool
    resolution_reason: str | None
    accepted_answer_id: int | None
    resolved_by: int | None
    resolved_at: datetime | None
    answers: list[AnswerOut]


class KnowledgeAuthor(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    role: TenantRole


class KnowledgeOut(KnowledgeIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    created_by: int
    is_archived: bool = False
    questions: list[QuestionOut]
    creator: KnowledgeAuthor
    viewed: bool = False
    task_ids: list[int] = Field(default_factory=list)


class TaskKnowledgeIn(BaseModel):
    knowledge_ids: list[Annotated[int, Field(gt=0)]] = Field(max_length=200)

    @model_validator(mode="after")
    def unique_knowledge(self):
        """Reject duplicate selections rather than creating conflicting rows."""
        if len(set(self.knowledge_ids)) != len(self.knowledge_ids):
            raise ValueError("Duplicate knowledge selection")
        return self


class KnowledgeReference(BaseModel):
    id: int
    title: str


class KnowledgeNotification(BaseModel):
    task_id: int
    task_title: str
    project_id: int
    executor_id: int
    executor_name: str
    knowledge: list[KnowledgeReference]


class KnowledgeEventOut(BaseModel):
    id: int
    project_id: int
    knowledge_id: int
    knowledge_title: str
    kind: Literal[
        "knowledge_created",
        "knowledge_updated",
        "question_created",
        "question_resolved",
        "knowledge_archived",
        "knowledge_restored",
    ]
    actor_name: str
    executor_name: str | None
    question_id: int | None
    created_at: datetime


class KnowledgeActivityOut(BaseModel):
    id: int
    project_id: int
    knowledge_id: int | None
    knowledge_title: str
    kind: Literal[
        "knowledge_created",
        "knowledge_updated",
        "knowledge_archived",
        "knowledge_restored",
        "knowledge_deleted",
        "question_created",
        "answer_created",
        "question_resolved",
        "task_need_opened",
        "task_need_satisfied",
        "task_need_added",
        "task_need_removed",
    ]
    actor_name: str
    entity_title: str | None
    question_id: int | None
    task_id: int | None
    created_at: datetime


class KnowledgeTaskOut(BaseModel):
    id: int
    title: str
    linked: bool


class KnowledgeTasksIn(BaseModel):
    task_ids: list[Annotated[int, Field(gt=0)]] = Field(max_length=200)

    @model_validator(mode="after")
    def unique_tasks(self):
        """Reject repeated task IDs before replacing personal links."""
        if len(set(self.task_ids)) != len(self.task_ids):
            raise ValueError("Duplicate tasks")
        return self


class TaskKnowledgeNeedOut(BaseModel):
    user_id: int
    task_id: int
    task_title: str
    knowledge_id: int
    knowledge_title: str
    status: Literal["open", "satisfied"]


class TaskKnowledgeNeedStatusIn(BaseModel):
    status: Literal["open", "satisfied"]
    user_id: int | None = Field(default=None, gt=0)
