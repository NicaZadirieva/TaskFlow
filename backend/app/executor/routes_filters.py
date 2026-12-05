import logging
from typing import Annotated

from fastapi import Depends, HTTPException

from app.user.current_user import CurrentUserDeps
from app.user.models import TenantRole

logger = logging.getLogger(__name__)


def must_not_be_client(current_user: CurrentUserDeps) -> CurrentUserDeps:
    if current_user.role == TenantRole.CLIENT:
        _reject_client_access()
    logger.info("Access granted")
    return current_user


def _reject_client_access() -> None:
    logger.warning("Access denied for client")
    raise HTTPException(status_code=403, detail="Не разрешён доступ клиентам")


MustNotBeClientDeps = Annotated[CurrentUserDeps, Depends(must_not_be_client)]
