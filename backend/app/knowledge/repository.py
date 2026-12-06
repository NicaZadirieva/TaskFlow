from datetime import UTC, datetime
from inspect import isawaitable
from typing import Annotated

from fastapi import Depends
from sqlalchemy import delete, exists, func, or_, select, update

from app.knowledge.models import (
    Knowledge,
    KnowledgeActivity,
    KnowledgeEvent,
    KnowledgeQuestion,
    KnowledgeView,
    TaskKnowledgeNeed,
)
from app.project.models import Project
from app.shared.db import DbSessionDeps
from app.task.access import active_assignment, task_scope
from app.task.models import Task
from app.user.models import TenantRole, User


class KnowledgeRepository:
    def __init__(self, session: DbSessionDeps):
        self.session = session

    async def list_entries(self, project_id: int):
        """Return project knowledge in creation order after service authorization."""
        return list(
            await self.session.scalars(
                select(Knowledge)
                .where(Knowledge.project_id == project_id)
                .order_by(Knowledge.id)
            )
        )

    async def list_activity(self, project_id: int, limit: int, offset: int):
        """Return one page of recent activity from the already-authorized project."""
        return list(
            await self.session.scalars(
                select(KnowledgeActivity)
                .where(KnowledgeActivity.project_id == project_id)
                .order_by(KnowledgeActivity.created_at.desc(), KnowledgeActivity.id.desc())
                .limit(limit)
                .offset(offset)
            )
        )

    async def viewed_ids(self, user_id: int, knowledge_ids: list[int]):
        """Return only the current user's viewed entries from this authorized collection."""
        return set(
            await self.session.scalars(
                select(KnowledgeView.knowledge_id).where(
                    KnowledgeView.user_id == user_id,
                    KnowledgeView.knowledge_id.in_(knowledge_ids),
                )
            )
        )

    async def linked_task_ids(self, user, project_id: int):
        """Find visible tasks linked by a knowledge selection or an executor question."""
        needs = (
            exists()
            .where(
                TaskKnowledgeNeed.task_id == Task.id,
                TaskKnowledgeNeed.knowledge_id == Knowledge.id,
            )
            .correlate(Task, Knowledge)
        )
        questions = (
            exists()
            .where(
                KnowledgeQuestion.task_id == Task.id,
                KnowledgeQuestion.knowledge_id == Knowledge.id,
            )
            .correlate(Task, Knowledge)
        )
        rows = await self.session.execute(
            select(Knowledge.id, Task.id)
            .select_from(Knowledge)
            .join(Task, Task.project_id == Knowledge.project_id)
            .where(
                Knowledge.project_id == project_id,
                task_scope(user),
                or_(needs, questions),
            )
            .order_by(Task.id)
        )
        result = {}
        for knowledge_id, task_id in rows.all():
            result.setdefault(knowledge_id, []).append(task_id)
        return result

    async def mark_viewed(self, user_id: int, knowledge_id: int):
        """Record a per-user view idempotently while the knowledge row is locked."""
        await self.session.scalar(
            select(Knowledge.id).where(Knowledge.id == knowledge_id).with_for_update()
        )
        viewed = await self.session.get(KnowledgeView, (knowledge_id, user_id))
        if viewed is None:
            self.session.add(KnowledgeView(knowledge_id=knowledge_id, user_id=user_id))
        await self.session.execute(
            update(KnowledgeEvent)
            .where(
                KnowledgeEvent.knowledge_id == knowledge_id,
                KnowledgeEvent.recipient_id == user_id,
                KnowledgeEvent.read_at.is_(None),
            )
            .values(read_at=datetime.now(UTC))
        )
        await self.session.commit()

    async def entry(self, project_id: int, knowledge_id: int):
        """Find an entry only within the authorized project."""
        return await self.session.scalar(
            select(Knowledge).where(
                Knowledge.id == knowledge_id, Knowledge.project_id == project_id
            )
        )

    async def question(self, project_id: int, question_id: int):
        """Find a question only within the authorized project and lock mutations."""
        return await self.session.scalar(
            select(KnowledgeQuestion)
            .join(Knowledge)
            .where(
                Knowledge.project_id == project_id, KnowledgeQuestion.id == question_id
            )
            .with_for_update()
        )

    async def assigned_task(self, user, project_id: int, task_id: int):
        """Check the current executor's active assignment in the same tenant/project."""
        stmt = select(Task.id).where(
            Task.id == task_id,
            Task.project_id == project_id,
            Task.tenant_id == user.tenant_id,
        )
        if user.role != TenantRole.OWNER:
            stmt = stmt.where(active_assignment(user.id))
        return await self.session.scalar(stmt)

    async def executor_task(self, user, task_id: int):
        """Lock an owned or actively assigned task within the caller's tenant."""
        stmt = (
            select(Task).where(Task.id == task_id, task_scope(user)).with_for_update()
        )
        if user.role != TenantRole.OWNER:
            stmt = stmt.where(active_assignment(user.id))
        return await self.session.scalar(stmt)

    async def selected_knowledge(self, task_id: int, user_id: int, project_id: int):
        """Read only this executor's choices, excluding knowledge from previous projects."""
        return list(
            await self.session.scalars(
                select(TaskKnowledgeNeed.knowledge_id)
                .join(Knowledge)
                .where(
                    TaskKnowledgeNeed.task_id == task_id,
                    TaskKnowledgeNeed.user_id == user_id,
                    Knowledge.project_id == project_id,
                )
                .order_by(TaskKnowledgeNeed.knowledge_id)
            )
        )

    async def own_project_tasks(self, user, project_id: int):
        """Lock only tasks currently assigned to this executor in the same tenant/project."""
        return list(
            await self.session.scalars(
                select(Task)
                .where(
                    Task.project_id == project_id,
                    Task.tenant_id == user.tenant_id,
                    active_assignment(user.id),
                )
                .order_by(Task.id)
                .with_for_update()
            )
        )

    async def own_knowledge_task_ids(self, user_id: int, knowledge_id: int):
        """Read one executor's existing task links for this knowledge."""
        return set(
            await self.session.scalars(
                select(TaskKnowledgeNeed.task_id).where(
                    TaskKnowledgeNeed.user_id == user_id,
                    TaskKnowledgeNeed.knowledge_id == knowledge_id,
                )
            )
        )

    async def project_needs(self, user, project_id: int):
        """List needs selected by the current owner or active executor in a project."""
        stmt = (
            select(TaskKnowledgeNeed, Task.title, Knowledge.title)
            .join(Task, Task.id == TaskKnowledgeNeed.task_id)
            .join(Knowledge, Knowledge.id == TaskKnowledgeNeed.knowledge_id)
            .where(
                Task.project_id == project_id,
                Task.tenant_id == user.tenant_id,
                Knowledge.project_id == project_id,
                task_scope(user),
            )
        )
        if user.role != TenantRole.OWNER:
            stmt = stmt.where(TaskKnowledgeNeed.user_id == user.id)
        return list((await self.session.execute(stmt)).all())

    async def personal_need(self, user_id: int, task_id: int, knowledge_id: int):
        """Return a personal need row for an authorized task and knowledge pair."""
        return await self.session.scalar(
            select(TaskKnowledgeNeed).where(
                TaskKnowledgeNeed.user_id == user_id,
                TaskKnowledgeNeed.task_id == task_id,
                TaskKnowledgeNeed.knowledge_id == knowledge_id,
            ).with_for_update()
        )

    async def replace_knowledge_tasks(
        self,
        user_id: int,
        knowledge_id: int,
        available_ids: set[int],
        selected_ids: list[int],
    ):
        """Replace personal links for active tasks without changing other executors or other knowledge."""
        await self.session.execute(
            delete(TaskKnowledgeNeed).where(
                TaskKnowledgeNeed.user_id == user_id,
                TaskKnowledgeNeed.knowledge_id == knowledge_id,
                TaskKnowledgeNeed.task_id.in_(available_ids),
            )
        )
        self.session.add_all(
            [
                TaskKnowledgeNeed(
                    user_id=user_id, knowledge_id=knowledge_id, task_id=task_id
                )
                for task_id in selected_ids
            ]
        )
        await self.session.commit()

    async def replace_selection(
        self, task_id: int, user_id: int, knowledge_ids: list[int]
    ):
        """Replace one executor's needs atomically while the task is locked."""
        await self.session.execute(
            delete(TaskKnowledgeNeed).where(
                TaskKnowledgeNeed.task_id == task_id,
                TaskKnowledgeNeed.user_id == user_id,
            )
        )
        self.session.add_all(
            [
                TaskKnowledgeNeed(
                    task_id=task_id, user_id=user_id, knowledge_id=knowledge_id
                )
                for knowledge_id in knowledge_ids
            ]
        )
        await self.session.commit()

    async def lock_entry(self, project_id: int, knowledge_id: int):
        """Lock a knowledge entry in its authorized project before editing it."""
        return await self.session.scalar(
            select(Knowledge)
            .where(Knowledge.id == knowledge_id, Knowledge.project_id == project_id)
            .with_for_update()
        )

    async def delete_entry(self, entry):
        """Delete an entry and rely on its declared cascades for dependent knowledge data."""
        deletion = self.session.delete(entry)
        if isawaitable(deletion):
            await deletion
        await self.session.commit()

    async def stage(self, item):
        """Flush a change so its generated ID can be used by events in the same transaction."""
        self.session.add(item)
        await self.session.flush()

    async def owners(self, tenant_id: int):
        """Return active owners in the current tenant only."""
        return list(
            await self.session.scalars(
                select(User.id).where(
                    User.tenant_id == tenant_id,
                    User.role == TenantRole.OWNER,
                    User.is_active.is_(True),
                )
            )
        )

    async def executor_name(self, user_id: int, tenant_id: int):
        """Identify a question's executor without exposing users outside the tenant."""
        return await self.session.scalar(
            select(User.name).where(
                User.id == user_id,
                User.tenant_id == tenant_id,
                User.role == TenantRole.TEAM,
            )
        )

    async def interested_executors(self, knowledge, tenant_id: int):
        """Find current project executors who authored, questioned or selected this knowledge."""
        question_author = (
            exists()
            .where(
                KnowledgeQuestion.knowledge_id == knowledge.id,
                KnowledgeQuestion.created_by == User.id,
            )
            .correlate(User)
        )
        selected = (
            exists()
            .where(
                TaskKnowledgeNeed.knowledge_id == knowledge.id,
                TaskKnowledgeNeed.user_id == User.id,
            )
            .correlate(User)
        )
        assigned = (
            exists()
            .where(
                Task.project_id == knowledge.project_id,
                Task.tenant_id == tenant_id,
                active_assignment(User.id).correlate(Task, User),
            )
            .correlate(User)
        )
        return list(
            await self.session.scalars(
                select(User.id).where(
                    User.tenant_id == tenant_id,
                    User.is_active.is_(True),
                    User.role == TenantRole.TEAM,
                    assigned,
                    or_(User.id == knowledge.created_by, question_author, selected),
                )
            )
        )

    async def commit_events(self, knowledge_id: int, actor_id: int, events):
        """Commit content and notifications atomically and invalidate other users' views."""
        await self.session.execute(
            delete(KnowledgeView).where(
                KnowledgeView.knowledge_id == knowledge_id,
                KnowledgeView.user_id != actor_id,
            )
        )
        self.session.add_all(events)
        await self.session.commit()

    def _event_scope(self, user):
        stmt = (
            select(KnowledgeEvent)
            .join(Knowledge)
            .join(Project, Project.id == Knowledge.project_id)
            .where(
                KnowledgeEvent.recipient_id == user.id,
                Project.tenant_id == user.tenant_id,
            )
        )
        if user.role == TenantRole.TEAM:
            stmt = stmt.where(
                exists()
                .where(
                    Task.project_id == Project.id,
                    Task.tenant_id == Project.tenant_id,
                    active_assignment(user.id),
                )
                .correlate(Project)
            )
        return stmt

    async def list_events(self, user):
        """List unread events only while the recipient can still access their project."""
        if user.role == TenantRole.CLIENT:
            return []
        stmt = (
            self._event_scope(user)
            .add_columns(Knowledge.project_id, Knowledge.title)
            .where(KnowledgeEvent.read_at.is_(None))
            .order_by(KnowledgeEvent.id.desc())
        )
        rows = await self.session.execute(stmt)
        return [
            {
                "id": event.id,
                "project_id": project_id,
                "knowledge_id": event.knowledge_id,
                "knowledge_title": title,
                "kind": event.kind,
                "actor_name": event.actor_name,
                "executor_name": event.executor_name,
                "question_id": event.question_id,
                "created_at": event.created_at,
            }
            for event, project_id, title in rows.all()
        ]

    async def read_event(self, user, event_id: int):
        """Acknowledge only an event owned by this accessible recipient; return whether found."""
        if user.role == TenantRole.CLIENT:
            return False
        event = await self.session.scalar(
            self._event_scope(user).where(KnowledgeEvent.id == event_id)
        )
        if event is None:
            return False
        event.read_at = datetime.now(UTC)
        await self.session.commit()
        return True

    async def save(self, item):
        """Commit a validated entry, question or answer and return it."""
        self.session.add(item)
        await self.session.commit()
        return item


KnowledgeRepositoryDeps = Annotated[KnowledgeRepository, Depends(KnowledgeRepository)]


async def get_missing_knowledge_counts(
    session, user, task_ids: list[int]
) -> dict[int, int]:
    """Count distinct unresolved knowledge across active executors of visible tasks."""
    if not task_ids:
        return {}
    questions = (
        exists()
        .where(KnowledgeQuestion.knowledge_id == Knowledge.id)
        .correlate(Knowledge)
    )
    open_questions = (
        exists()
        .where(
            KnowledgeQuestion.knowledge_id == Knowledge.id,
            KnowledgeQuestion.resolved.is_(False),
        )
        .correlate(Knowledge)
    )
    stmt = (
        select(Task.id, func.count(func.distinct(Knowledge.id)))
        .join(TaskKnowledgeNeed, TaskKnowledgeNeed.task_id == Task.id)
        .join(Knowledge, Knowledge.id == TaskKnowledgeNeed.knowledge_id)
        .join(User, User.id == TaskKnowledgeNeed.user_id)
        .where(
            Task.id.in_(task_ids),
            task_scope(user),
            Knowledge.project_id == Task.project_id,
            User.tenant_id == Task.tenant_id,
            User.is_active.is_(True),
            or_(
                User.role == TenantRole.OWNER,
                active_assignment(TaskKnowledgeNeed.user_id).correlate(
                    Task, TaskKnowledgeNeed
                ),
            ),
            or_(~questions, open_questions),
        )
        .group_by(Task.id)
    )
    return dict((await session.execute(stmt)).all())


async def get_owner_knowledge_notifications(session, user):
    """Return live unresolved knowledge requests, grouped by task and active executor."""
    if user.role != TenantRole.OWNER:
        return []
    questions = (
        exists()
        .where(KnowledgeQuestion.knowledge_id == Knowledge.id)
        .correlate(Knowledge)
    )
    open_questions = (
        exists()
        .where(
            KnowledgeQuestion.knowledge_id == Knowledge.id,
            KnowledgeQuestion.resolved.is_(False),
        )
        .correlate(Knowledge)
    )
    stmt = (
        select(
            Task.id,
            Task.title,
            Task.project_id,
            User.id,
            User.name,
            Knowledge.id,
            Knowledge.title,
        )
        .join(TaskKnowledgeNeed, TaskKnowledgeNeed.task_id == Task.id)
        .join(Knowledge, Knowledge.id == TaskKnowledgeNeed.knowledge_id)
        .join(User, User.id == TaskKnowledgeNeed.user_id)
        .where(
            task_scope(user),
            Knowledge.project_id == Task.project_id,
            User.tenant_id == Task.tenant_id,
            User.is_active.is_(True),
            User.role == TenantRole.TEAM,
            active_assignment(TaskKnowledgeNeed.user_id).correlate(
                Task, TaskKnowledgeNeed
            ),
            or_(~questions, open_questions),
        )
        .order_by(Task.id, User.id, Knowledge.id)
    )
    grouped = {}
    for (
        task_id,
        title,
        project_id,
        executor_id,
        executor_name,
        knowledge_id,
        knowledge_title,
    ) in (await session.execute(stmt)).all():
        key = (task_id, executor_id)
        if key not in grouped:
            grouped[key] = {
                "task_id": task_id,
                "task_title": title,
                "project_id": project_id,
                "executor_id": executor_id,
                "executor_name": executor_name,
                "knowledge": [],
            }
        grouped[key]["knowledge"].append({"id": knowledge_id, "title": knowledge_title})
    return list(grouped.values())
