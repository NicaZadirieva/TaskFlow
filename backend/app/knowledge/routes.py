from fastapi import APIRouter

from app.knowledge.schema import (
    AnswerIn,
    AnswerOut,
    KnowledgeEventOut,
    KnowledgeIn,
    KnowledgeNotification,
    KnowledgeOut,
    KnowledgeTaskOut,
    KnowledgeTasksIn,
    QuestionIn,
    QuestionOut,
    ResolutionIn,
    TaskKnowledgeIn,
)
from app.knowledge.service import KnowledgeServiceDeps
from app.task.access import ActiveUserDeps

router = APIRouter(prefix="/v1/project/{project_id}/knowledge", tags=["Knowledge"])


@router.get("", response_model=list[KnowledgeOut])
async def list_knowledge(
    project_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """Read the knowledge base of an accessible project."""
    return await service.list_entries(user, project_id)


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


selection_router = APIRouter(prefix="/v1/task/{task_id}/knowledge", tags=["Knowledge"])


@selection_router.get("", response_model=TaskKnowledgeIn)
async def get_task_knowledge(
    task_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """Read the caller's personal knowledge needs for an assigned task."""
    return TaskKnowledgeIn(
        knowledge_ids=await service.get_task_selection(user, task_id)
    )


@selection_router.put("", status_code=204)
async def save_task_knowledge(
    task_id: int,
    dto: TaskKnowledgeIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Replace the caller's personal knowledge needs for an assigned task."""
    await service.save_task_selection(user, task_id, dto.knowledge_ids)


notification_router = APIRouter(prefix="/v1/knowledge", tags=["Knowledge"])


@notification_router.get("/notifications", response_model=list[KnowledgeNotification])
async def knowledge_notifications(service: KnowledgeServiceDeps, user: ActiveUserDeps):
    """Notify the tenant owner about unresolved knowledge needed by task executors."""
    return await service.notifications(user)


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


@notification_router.get("/events", response_model=list[KnowledgeEventOut])
async def knowledge_events(service: KnowledgeServiceDeps, user: ActiveUserDeps):
    """Read personal unread knowledge events for owners and executors."""
    return await service.events(user)


@notification_router.post("/events/{event_id}/read", status_code=204)
async def read_knowledge_event(
    event_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """Acknowledge one event belonging to the authenticated recipient."""
    await service.read_event(user, event_id)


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
