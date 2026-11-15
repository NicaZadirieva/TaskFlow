from typing import Annotated

from fastapi import Depends
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from app.github_label.models import GithubLabel, task_github_label
from app.shared.db import DbSessionDeps


class GithubLabelRepo:
    def __init__(self, db_session: DbSessionDeps):
        self.db_session = db_session

    async def clear_task_tags(self, task_id: int) -> None:
        """Remove links for an already authorized task without committing its transaction."""
        await self.db_session.execute(
            delete(task_github_label).where(task_github_label.c.task_id == task_id)
        )

    async def save(self, tag: GithubLabel) -> GithubLabel:
        self.db_session.add(tag)
        await self.db_session.commit()
        await self.db_session.refresh(tag)
        return tag

    async def get_all(self, tenant_id: int) -> list[GithubLabel]:
        stmt = select(GithubLabel).where(GithubLabel.tenant_id == tenant_id)
        res = await self.db_session.execute(stmt)
        return list(res.scalars().all())

    async def get(self, name: str, tenant_id: int) -> GithubLabel | None:
        stmt = select(GithubLabel).where(
            GithubLabel.tenant_id == tenant_id,
            GithubLabel.name == name,
        )
        res = await self.db_session.execute(stmt)
        return res.scalar_one_or_none()

    async def attach_or_create(
        self,
        task_id: int,
        tenant_id: int,
        name: str,
        *,
        commit: bool = True,
    ) -> GithubLabel:
        """
        Привязывает GithubLabel к задаче по task_id.
        Если метки с таким name у tenant нет — создаёт её.
        """
        label = await self.get(name=name, tenant_id=tenant_id)

        if label is None:
            label = await self._create_label(name, tenant_id)

        insert_stmt = (
            insert(task_github_label)
            .values(task_id=task_id, github_label_id=label.id)
            .on_conflict_do_nothing(index_elements=["task_id", "github_label_id"])
        )
        await self.db_session.execute(insert_stmt)
        if commit:
            await self.db_session.commit()

        return label

    async def _create_label(self, name: str, tenant_id: int) -> GithubLabel:
        label = GithubLabel(tenant_id=tenant_id, name=name)
        try:
            async with self.db_session.begin_nested():
                self.db_session.add(label)
                await self.db_session.flush()
        except IntegrityError:
            # Another transaction may create the same tenant label before the flush.
            existing = await self.get(name=name, tenant_id=tenant_id)
            if existing is None:
                raise
            return existing
        return label


def get_github_label_repository(db_session: DbSessionDeps):
    return GithubLabelRepo(db_session)


GithubLabelRepoDeps = Annotated[GithubLabelRepo, Depends(get_github_label_repository)]
