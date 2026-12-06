from typing import Annotated

from fastapi import Depends
from minio import Minio

from app.shared.settings import settings


def get_minio_client() -> Minio | None:
    if not settings.MINIO_API_URL:
        return None
    return Minio(
        settings.MINIO_API_URL,
        access_key=settings.MINIO_ACCESS_KEY or None,
        secret_key=settings.MINIO_SECRET_KEY or None,
        secure=settings.MINIO_SECURE,
    )


MinioClientDeps = Annotated[Minio | None, Depends(get_minio_client)]
