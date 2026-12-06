from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException

from app.knowledge.models import (
    Knowledge,
    KnowledgeActivity,
    KnowledgeAnswer,
    KnowledgeEvent,
    KnowledgeQuestion,
)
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

    async def events(self, user):
        """Read the recipient's durable knowledge notifications within current project access."""
        return await self.repository.list_events(user)

    async def read_event(self, user, event_id: int):
        """Acknowledge a personal notification, hiding inaccessible events with 404."""
        if not await self.repository.read_event(user, event_id):
            raise HTTPException(404, "Notification not found")

    async def project_activity(self, user, project_id: int, limit: int, offset: int):
        """Read one page of activity for a project the caller can access."""
        await self.authorize(user, project_id)
        return await self.repository.list_activity(project_id, limit, offset)

    async def _save_change(
        self, item, knowledge, actor, owner_kind=None, question=None,
        activity_kind=None,
    ):
        await self.repository.stage(item)
        executor_name = None
        if question is not None:
            executor_name = await self.repository.executor_name(
                question.created_by, actor.tenant_id
            )
        recipients = {}
        if owner_kind is not None:
            for owner_id in await self.repository.owners(actor.tenant_id):
                recipients[owner_id] = owner_kind
        for executor_id in await self.repository.interested_executors(
            knowledge, actor.tenant_id
        ):
            if executor_id != actor.id:
                recipients[executor_id] = "knowledge_updated"
        events = [
            KnowledgeEvent(
                knowledge_id=knowledge.id,
                recipient_id=recipient_id,
                kind=kind,
                actor_name=actor.name,
                executor_name=executor_name,
                question_id=question.id if question is not None else None,
            )
            for recipient_id, kind in recipients.items()
        ]
        if activity_kind is None:
            if isinstance(item, Knowledge):
                activity_kind = "knowledge_created"
            elif isinstance(item, KnowledgeQuestion):
                activity_kind = "question_created"
            elif isinstance(item, KnowledgeAnswer):
                activity_kind = "answer_created"
        entity_title = None
        question_id = None
        task_id = None
        if isinstance(item, KnowledgeQuestion):
            entity_title = item.text[:5000]
            question_id = item.id
            task_id = item.task_id
        elif isinstance(item, KnowledgeAnswer):
            entity_title = item.text[:5000]
            question_id = question.id if question is not None else None
            task_id = question.task_id if question is not None else None
        elif question is not None:
            entity_title = question.text
            question_id = question.id
            task_id = question.task_id
        self.repository.session.add(KnowledgeActivity(
            project_id=knowledge.project_id,
            knowledge_id=knowledge.id,
            knowledge_title=knowledge.title,
            kind=activity_kind,
            actor_name=actor.name,
            entity_title=entity_title,
            question_id=question_id,
            task_id=task_id,
        ))
        await self.repository.commit_events(knowledge.id, actor.id, events)
        return item

    async def update_entry(
        self, user, project_id: int, knowledge_id: int, dto: KnowledgeIn
    ):
        """Let an owner or the executor author edit an entry; notify affected executors on changes."""
        await self.authorize(user, project_id, internal=True)
        entry = await self.repository.lock_entry(project_id, knowledge_id)
        if entry is None:
            raise HTTPException(404, "Knowledge not found")
        if user.role != TenantRole.OWNER and entry.created_by != user.id:
            raise HTTPException(403, "Knowledge author or owner access required")
        if entry.title == dto.title and entry.description == dto.description:
            return
        entry.title = dto.title
        entry.description = dto.description
        await self._save_change(entry, entry, user, activity_kind="knowledge_updated")

    async def set_archived(self, user, project_id: int, knowledge_id: int, archived: bool):
        """Archive or restore an entry only for its author or project owner."""
        await self.authorize(user, project_id, internal=True)
        entry = await self.repository.lock_entry(project_id, knowledge_id)
        if entry is None:
            raise HTTPException(404, "Knowledge not found")
        if user.role != TenantRole.OWNER and entry.created_by != user.id:
            raise HTTPException(403, "Knowledge author or owner access required")
        if entry.is_archived == archived:
            return
        entry.is_archived = archived
        await self._save_change(
            entry, entry, user,
            owner_kind="knowledge_archived" if archived else "knowledge_restored",
            activity_kind="knowledge_archived" if archived else "knowledge_restored",
        )

    async def delete_entry(self, user, project_id: int, knowledge_id: int):
        """Permanently delete an entry only for its author or project owner."""
        await self.authorize(user, project_id, internal=True)
        entry = await self.repository.lock_entry(project_id, knowledge_id)
        if entry is None:
            raise HTTPException(404, "Knowledge not found")
        if user.role != TenantRole.OWNER and entry.created_by != user.id:
            raise HTTPException(403, "Knowledge author or owner access required")
        self.repository.session.add(KnowledgeActivity(
            project_id=entry.project_id,
            knowledge_id=entry.id,
            knowledge_title=entry.title,
            kind="knowledge_deleted",
            actor_name=user.name,
        ))
        await self.repository.delete_entry(entry)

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
        return await self._save_change(
            entry, entry, user, owner_kind="knowledge_created"
        )

    async def mark_viewed(self, user, project_id: int, knowledge_id: int):
        """Mark an accessible knowledge as viewed for this user only; otherwise raise 404."""
        await self.authorize(user, project_id)
        entry = await self.repository.entry(project_id, knowledge_id)
        if entry is None:
            raise HTTPException(404, "Knowledge not found")
        await self.repository.mark_viewed(user.id, knowledge_id)

    async def create_question(
        self, user, project_id: int, knowledge_id: int, dto: QuestionIn
    ):
        """Ask a question; optional task links require an active assignment."""
        await self.authorize(user, project_id, internal=True)
        entry = await self.repository.lock_entry(project_id, knowledge_id)
        if entry is None:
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
        return await self._save_change(
            question,
            entry,
            user,
            owner_kind="question_created" if user.role == TenantRole.TEAM else None,
            question=question,
        )

    async def knowledge_tasks(self, user, project_id: int, knowledge_id: int):
        """List the executor's active tasks with personal selection state for this knowledge."""
        await self.authorize(user, project_id, internal=True)
        if await self.repository.entry(project_id, knowledge_id) is None:
            raise HTTPException(404, "Knowledge not found")
        tasks = await self.repository.own_project_tasks(user, project_id)
        selected = await self.repository.own_knowledge_task_ids(user.id, knowledge_id)
        return [
            {"id": task.id, "title": task.title, "linked": task.id in selected}
            for task in tasks
        ]

    async def save_knowledge_tasks(
        self, user, project_id: int, knowledge_id: int, task_ids: list[int]
    ):
        """Link knowledge only to the caller's active assignments in this project; reject all other IDs."""
        await self.authorize(user, project_id, internal=True)
        entry = await self.repository.entry(project_id, knowledge_id)
        if entry is None:
            raise HTTPException(404, "Knowledge not found")
        tasks = await self.repository.own_project_tasks(user, project_id)
        available_ids = {task.id for task in tasks}
        if not set(task_ids).issubset(available_ids):
            raise HTTPException(404, "Assigned task not found")
        existing_ids = await self.repository.own_knowledge_task_ids(user.id, knowledge_id)
        task_titles = {task.id: task.title for task in tasks}
        self._stage_need_activities(
            user,
            project_id,
            knowledge_id,
            entry.title,
            existing_ids & available_ids,
            set(task_ids),
            task_titles,
        )
        await self.repository.replace_knowledge_tasks(
            user.id, knowledge_id, available_ids, task_ids
        )

    def _stage_need_activities(
        self, user, project_id, knowledge_id, knowledge_title,
        existing_task_ids, selected_task_ids, task_titles,
    ):
        for task_id in selected_task_ids - existing_task_ids:
            self.repository.session.add(KnowledgeActivity(
                project_id=project_id,
                knowledge_id=knowledge_id,
                knowledge_title=knowledge_title,
                kind="task_need_added",
                actor_name=user.name,
                entity_title=task_titles[task_id],
                task_id=task_id,
            ))
        for task_id in existing_task_ids - selected_task_ids:
            self.repository.session.add(KnowledgeActivity(
                project_id=project_id,
                knowledge_id=knowledge_id,
                knowledge_title=knowledge_title,
                kind="task_need_removed",
                actor_name=user.name,
                entity_title=task_titles[task_id],
                task_id=task_id,
            ))

    async def project_needs(self, user, project_id: int):
        """List task needs in an accessible project, limited to caller or visible owner tasks."""
        await self.authorize(user, project_id, internal=True)
        rows = await self.repository.project_needs(user, project_id)
        return [
            {
                "task_id": need.task_id,
                "user_id": need.user_id,
                "task_title": task_title,
                "knowledge_id": need.knowledge_id,
                "knowledge_title": knowledge_title,
                "status": "satisfied" if need.satisfied else "open",
            }
            for need, task_title, knowledge_title in rows
        ]

    async def update_project_need(
        self, user, project_id: int, task_id: int, knowledge_id: int, status: str, target_user_id: int | None = None
    ):
        """Update one need only for its executor or an owner with visible project task access."""
        await self.authorize(user, project_id, internal=True)
        task = await self.repository.executor_task(user, task_id)
        if task is None or task.project_id != project_id:
            raise HTTPException(404, "Task not found")
        entry = await self.repository.entry(project_id, knowledge_id)
        if entry is None:
            raise HTTPException(404, "Knowledge not found")
        if target_user_id is not None and user.role != TenantRole.OWNER:
            raise HTTPException(403, "Only an owner can update another executor's need")
        need_user_id = target_user_id or user.id
        need = await self.repository.personal_need(need_user_id, task_id, knowledge_id)
        if need is None:
            raise HTTPException(404, "Knowledge need not found")
        need.satisfied = status == "satisfied"
        self.repository.session.add(KnowledgeActivity(
            project_id=project_id,
            knowledge_id=entry.id,
            knowledge_title=entry.title,
            kind="task_need_satisfied" if need.satisfied else "task_need_opened",
            actor_name=user.name,
            entity_title=task.title,
            task_id=task.id,
        ))
        await self.repository.session.commit()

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
        entries = await self.repository.list_entries(task.project_id)
        entries_by_id = {entry.id: entry for entry in entries}
        available = set(entries_by_id)
        if not set(knowledge_ids).issubset(available):
            raise HTTPException(404, "Knowledge not found in task project")
        existing_ids = set(await self.repository.selected_knowledge(task.id, user.id, task.project_id))
        selected_ids = set(knowledge_ids)
        for knowledge_id in selected_ids - existing_ids:
            entry = entries_by_id[knowledge_id]
            self.repository.session.add(KnowledgeActivity(
                project_id=task.project_id,
                knowledge_id=knowledge_id,
                knowledge_title=entry.title,
                kind="task_need_added",
                actor_name=user.name,
                entity_title=task.title,
                task_id=task.id,
            ))
        for knowledge_id in existing_ids - selected_ids:
            entry = entries_by_id[knowledge_id]
            self.repository.session.add(KnowledgeActivity(
                project_id=task.project_id,
                knowledge_id=knowledge_id,
                knowledge_title=entry.title,
                kind="task_need_removed",
                actor_name=user.name,
                entity_title=task.title,
                task_id=task.id,
            ))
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
        question = await self._question(user, project_id, question_id)
        entry = await self.repository.entry(project_id, question.knowledge_id)
        values = dto.model_dump()
        if user.role == TenantRole.CLIENT:
            values.update(await self._client_answer_attribution(user, project_id))
        answer = KnowledgeAnswer(question_id=question_id, created_by=user.id, **values)
        return await self._save_change(answer, entry, user, question=question)

    async def _client_answer_attribution(self, user, project_id: int) -> dict:
        projects = await self.projects.list_accessible_projects(user, project_id)
        job_title = self._client_job_title(projects[0].clients, user.id)
        return {
            "is_client": True,
            "client_name": user.name,
            "client_job_title": job_title,
        }

    @staticmethod
    def _client_job_title(clients, user_id: int) -> str | None:
        for client in clients:
            if client.user_id == user_id:
                return client.job_title
        return None

    async def resolve(self, user, project_id: int, question_id: int, dto: ResolutionIn):
        """Close a question as its author or owner; accepted answers must belong to it."""
        question = await self._question(user, project_id, question_id)
        if not _is_question_author_or_owner(user, question):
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
        entry = await self.repository.entry(project_id, question.knowledge_id)
        executor_name = await self.repository.executor_name(
            question.created_by, user.tenant_id
        )
        await self._save_change(
            question,
            entry,
            user,
            owner_kind="question_resolved" if executor_name is not None else None,
            question=question,
            activity_kind="question_resolved",
        )


KnowledgeServiceDeps = Annotated[KnowledgeService, Depends(KnowledgeService)]


def _is_question_author_or_owner(user, question: KnowledgeQuestion) -> bool:
    if user.role == TenantRole.OWNER:
        return True
    return user.role == TenantRole.TEAM and question.created_by == user.id
