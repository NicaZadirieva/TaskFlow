from typing import Annotated

from fastapi import APIRouter, Query

from app.knowledge.schema import (
    AnswerIn,
    AnswerOut,
    KnowledgeActivityOut,
    KnowledgeIn,
    KnowledgeOut,
    KnowledgeTaskOut,
    KnowledgeTasksIn,
    QuestionIn,
    QuestionOut,
    ResolutionIn,
    TaskKnowledgeNeedOut,
    TaskKnowledgeNeedStatusIn,
)
from app.knowledge.service import KnowledgeServiceDeps
from app.task.access import ActiveUserDeps

router = APIRouter(prefix="/v1/project/{project_id}/knowledge", tags=["Knowledge"])


@router.delete("/{knowledge_id}", status_code=204)
async def delete_knowledge(
    project_id: int,
    knowledge_id: int,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Permanently delete a project knowledge entry as its author or owner."""
    await service.delete_entry(user, project_id, knowledge_id)


@router.get("", response_model=list[KnowledgeOut])
async def list_knowledge(
    project_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """Read the knowledge base of an accessible project."""
    return await service.list_entries(user, project_id)


@router.get("/activity", response_model=list[KnowledgeActivityOut])
async def project_knowledge_activity(
    project_id: int,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Read one page of the accessible project's knowledge activity timeline."""
    return await service.project_activity(user, project_id, limit, offset)


@router.post("", response_model=KnowledgeOut, status_code=201)
async def create_knowledge(
    project_id: int,
    dto: KnowledgeIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Record missing knowledge for a project."""
    return await service.create_entry(user, project_id, dto)


@router.post("/{knowledge_id}/questions", response_model=QuestionOut, status_code=201)
async def create_question(
    project_id: int,
    knowledge_id: int,
    dto: QuestionIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Ask an executor's question about an entry."""
    return await service.create_question(user, project_id, knowledge_id, dto)


@router.post(
    "/questions/{question_id}/answers", response_model=AnswerOut, status_code=201
)
async def create_answer(
    project_id: int,
    question_id: int,
    dto: AnswerIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Save an answer with optional external client attribution."""
    return await service.answer(user, project_id, question_id, dto)


@router.post("/questions/{question_id}/resolve", status_code=204)
async def resolve_question(
    project_id: int,
    question_id: int,
    dto: ResolutionIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Resolve a question using a reason or an accepted answer."""
    await service.resolve(user, project_id, question_id, dto)


@router.post("/{knowledge_id}/view", status_code=204)
async def mark_knowledge_viewed(
    project_id: int,
    knowledge_id: int,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Persist the current participant's view without modifying other users' state."""
    await service.mark_viewed(user, project_id, knowledge_id)


@router.put("/{knowledge_id}", status_code=204)
async def update_knowledge(
    project_id: int,
    knowledge_id: int,
    dto: KnowledgeIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Edit knowledge as its author or owner and notify affected executors."""
    await service.update_entry(user, project_id, knowledge_id, dto)


@router.patch("/{knowledge_id}/archive", status_code=204)
async def set_knowledge_archived(
    project_id: int,
    knowledge_id: int,
    archived: bool,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Archive or restore a project knowledge entry as its author or owner."""
    await service.set_archived(user, project_id, knowledge_id, archived)


@router.get("/{knowledge_id}/tasks", response_model=list[KnowledgeTaskOut])
async def own_knowledge_tasks(
    project_id: int,
    knowledge_id: int,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """List only the caller's active project tasks for linking knowledge."""
    return await service.knowledge_tasks(user, project_id, knowledge_id)


@router.put("/{knowledge_id}/tasks", status_code=204)
async def link_knowledge_tasks(
    project_id: int,
    knowledge_id: int,
    dto: KnowledgeTasksIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Replace this executor's task links without affecting others' selections."""
    await service.save_knowledge_tasks(user, project_id, knowledge_id, dto.task_ids)


@router.get("/needs", response_model=list[TaskKnowledgeNeedOut])
async def project_knowledge_needs(
    project_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """List the current participant's knowledge needs for accessible project tasks."""
    return await service.project_needs(user, project_id)


@router.patch("/needs/{task_id}/{knowledge_id}", status_code=204)
async def update_project_knowledge_need(
    project_id: int,
    task_id: int,
    knowledge_id: int,
    dto: TaskKnowledgeNeedStatusIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Change one personal task need status after checking assignment and project scope."""
    await service.update_project_need(
        user, project_id, task_id, knowledge_id, dto.status, dto.user_id
    )
