from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from app.knowledge.models import Knowledge, KnowledgeAnswer, KnowledgeQuestion
from app.knowledge.repository import (
    KnowledgeRepositoryDeps,
    get_owner_knowledge_notifications,
)
from app.knowledge.schema import (
    AnswerIn,
    KnowledgeIn,
    KnowledgeOut,
    QuestionIn,
    ResolutionIn,
)
from app.project.repository import ProjectRepositoryDeps
from app.user.models import TenantRole


class KnowledgeService:
    def __init__(
        self, repository: KnowledgeRepositoryDeps, projects: ProjectRepositoryDeps
    ):
        self.repository = repository
        self.projects = projects

    async def notifications(self, user):
        """Read owner-only knowledge requests; other roles receive an empty list."""
        return await get_owner_knowledge_notifications(self.repository.session, user)

    async def authorize(self, user, project_id: int, internal: bool = False):
        """Require project membership; internal writes exclude client users."""
        if not await self.projects.list_accessible_projects(user, project_id):
            raise HTTPException(404, "Project not found")
        if internal and user.role == TenantRole.CLIENT:
            raise HTTPException(403, "Executor or owner access required")

    async def list_entries(self, user, project_id: int):
        """Read knowledge for an accessible project, rejecting cross-tenant access."""
        await self.authorize(user, project_id)
        entries = await self.repository.list_entries(project_id)
        viewed = await self.repository.viewed_ids(
            user.id, [entry.id for entry in entries]
        )
        tasks = await self.repository.linked_task_ids(user, project_id)
        return [
            KnowledgeOut.model_validate(entry).model_copy(
                update={
                    "viewed": entry.id in viewed,
                    "task_ids": tasks.get(entry.id, []),
                }
            )
            for entry in entries
        ]

    async def create_entry(self, user, project_id: int, dto: KnowledgeIn):
        """Create a knowledge need for an owner or active project executor."""
        await self.authorize(user, project_id, internal=True)
        entry = Knowledge(
            project_id=project_id,
            created_by=user.id,
            creator=user,
            questions=[],
            **dto.model_dump(),
        )
        return await self.repository.save(entry)

    async def mark_viewed(self, user, project_id: int, knowledge_id: int):
        """Mark an accessible knowledge as viewed for this user only; otherwise raise 404."""
        await self.authorize(user, project_id)
        if await self.repository.entry(project_id, knowledge_id) is None:
            raise HTTPException(404, "Knowledge not found")
        await self.repository.mark_viewed(user.id, knowledge_id)

    async def create_question(
        self, user, project_id: int, knowledge_id: int, dto: QuestionIn
    ):
        """Ask a question; optional task links require an active assignment."""
        await self.authorize(user, project_id, internal=True)
        if not await self.repository.entry(project_id, knowledge_id):
            raise HTTPException(404, "Knowledge not found")
        if dto.task_id is not None and not await self.repository.assigned_task(
            user, project_id, dto.task_id
        ):
            raise HTTPException(404, "Assigned task not found")
        question = KnowledgeQuestion(
            knowledge_id=knowledge_id,
            created_by=user.id,
            answers=[],
            **dto.model_dump(),
        )
        return await self.repository.save(question)

    async def _executor_task(self, user, task_id: int):
        if user.role == TenantRole.CLIENT:
            raise HTTPException(403, "Executor or owner access required")
        task = await self.repository.executor_task(user, task_id)
        if task is None:
            raise HTTPException(404, "Assigned task not found")
        if task.project_id is None:
            raise HTTPException(422, "Task must belong to a project")
        return task

    async def get_task_selection(self, user, task_id: int):
        """Read the current executor's missing knowledge for an accessible task."""
        task = await self._executor_task(user, task_id)
        return await self.repository.selected_knowledge(
            task.id, user.id, task.project_id
        )

    async def save_task_selection(self, user, task_id: int, knowledge_ids: list[int]):
        """Save personal knowledge needs; reject entries belonging to other projects."""
        task = await self._executor_task(user, task_id)
        available = {
            entry.id for entry in await self.repository.list_entries(task.project_id)
        }
        if not set(knowledge_ids).issubset(available):
            raise HTTPException(404, "Knowledge not found in task project")
        await self.repository.replace_selection(task.id, user.id, knowledge_ids)

    async def _question(self, user, project_id, question_id):
        await self.authorize(user, project_id)
        question = await self.repository.question(project_id, question_id)
        if question is None:
            raise HTTPException(404, "Question not found")
        if question.resolved:
            raise HTTPException(409, "Question is already resolved")
        return question

    async def answer(self, user, project_id: int, question_id: int, dto: AnswerIn):
        """Append an attributed answer; client accounts always answer as themselves."""
        await self._question(user, project_id, question_id)
        values = dto.model_dump()
        if user.role == TenantRole.CLIENT:
            values.update(is_client=True, client_name=user.name, client_job_title=None)
            projects = await self.projects.list_accessible_projects(user, project_id)
            for client in projects[0].clients:
                if client.user_id == user.id:
                    values["client_job_title"] = client.job_title
        answer = KnowledgeAnswer(question_id=question_id, created_by=user.id, **values)
        return await self.repository.save(answer)

    async def resolve(self, user, project_id: int, question_id: int, dto: ResolutionIn):
        """Close a question as its author or owner; accepted answers must belong to it."""
        question = await self._question(user, project_id, question_id)
        if user.role != TenantRole.OWNER and (
            user.role != TenantRole.TEAM or question.created_by != user.id
        ):
            raise HTTPException(403, "Question author or owner access required")
        if dto.accepted_answer_id is not None and dto.accepted_answer_id not in {
            answer.id for answer in question.answers
        }:
            raise HTTPException(422, "Accepted answer must belong to this question")
        question.resolved = True
        question.resolution_reason = dto.reason
        question.accepted_answer_id = dto.accepted_answer_id
        question.resolved_by = user.id
        question.resolved_at = datetime.now(UTC)
        await self.repository.save(question)


KnowledgeServiceDeps = Annotated[KnowledgeService, Depends(KnowledgeService)]
