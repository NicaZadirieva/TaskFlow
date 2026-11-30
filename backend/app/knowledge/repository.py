from typing import Annotated

from fastapi import Depends
from sqlalchemy import delete, exists, func, or_, select

from app.knowledge.models import (
    Knowledge,
    KnowledgeQuestion,
    KnowledgeView,
    TaskKnowledgeNeed,
)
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
