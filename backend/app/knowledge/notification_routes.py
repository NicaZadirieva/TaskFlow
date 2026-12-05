from fastapi import APIRouter

from app.knowledge.schema import KnowledgeEventOut, KnowledgeNotification
from app.knowledge.service import KnowledgeServiceDeps
from app.task.access import ActiveUserDeps

router = APIRouter(prefix="/v1/knowledge", tags=["Knowledge"])


@router.get("/notifications", response_model=list[KnowledgeNotification])
async def knowledge_notifications(service: KnowledgeServiceDeps, user: ActiveUserDeps):
    """Notify the tenant owner about unresolved knowledge needed by task executors."""
    return await service.notifications(user)


@router.get("/events", response_model=list[KnowledgeEventOut])
async def knowledge_events(service: KnowledgeServiceDeps, user: ActiveUserDeps):
    """Read personal unread knowledge events for owners and executors."""
    return await service.events(user)


@router.post("/events/{event_id}/read", status_code=204)
async def read_knowledge_event(
    event_id: int, service: KnowledgeServiceDeps, user: ActiveUserDeps
):
    """Acknowledge one event belonging to the authenticated recipient."""
    await service.read_event(user, event_id)
