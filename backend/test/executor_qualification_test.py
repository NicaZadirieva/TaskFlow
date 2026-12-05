import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.executor.repository import QualificationRepository
from app.task.access import require_qualified_roles


def test_qualification_repository_skips_empty_input_without_query():
    session = Mock(execute=AsyncMock())
    assert asyncio.run(QualificationRepository(session).get_qualified_roles(3, set())) == {}
    session.execute.assert_not_awaited()


def test_qualification_repository_preserves_empty_users_and_roles():
    session = Mock(
        execute=AsyncMock(return_value=[(1, "Backend"), (1, "QA"), (2, None)])
    )
    result = asyncio.run(QualificationRepository(session).get_qualified_roles(3, {1, 2}))
    assert result == {1: {"Backend", "QA"}, 2: set()}
    query = session.execute.call_args.args[0]
    assert '"user".tenant_id' in str(query)


def test_qualification_validator_is_pure_and_checks_every_new_role():
    require_qualified_roles([(1, "Backend")], {1: {"Backend"}})
    with pytest.raises(HTTPException) as error:
        require_qualified_roles([(1, "Backend")], {1: set()})
    assert error.value.status_code == 422


def test_qualification_validator_skips_existing_pairs_and_returns_not_found_first():
    require_qualified_roles([(1, "Old")], {}, [(1, "Old")])
    with pytest.raises(HTTPException) as error:
        require_qualified_roles([(2, "QA"), (1, "Unknown")], {1: set()})
    assert error.value.status_code == 404
