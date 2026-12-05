from fastapi import APIRouter

from app.knowledge.schema import TaskKnowledgeIn
from app.knowledge.service import KnowledgeServiceDeps
from app.task.access import ActiveUserDeps

router = APIRouter(prefix="/v1/task/{task_id}/knowledge", tags=["Knowledge"])


@router.get("", response_model=TaskKnowledgeIn)
async def get_task_knowledge(
    task_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """Read the caller's personal knowledge needs for an assigned task."""
    return TaskKnowledgeIn(
        knowledge_ids=await service.get_task_selection(user, task_id)
    )


@router.put("", status_code=204)
async def save_task_knowledge(
    task_id: int,
    dto: TaskKnowledgeIn,
    service: KnowledgeServiceDeps,
    user: ActiveUserDeps,
):
    """Replace the caller's personal knowledge needs for an assigned task."""
    await service.save_task_selection(user, task_id, dto.knowledge_ids)
