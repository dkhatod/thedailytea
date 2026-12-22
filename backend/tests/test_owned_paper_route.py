"""Paper lookup passes the authenticated owner to the paper service."""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import papers
from app.core.auth.service import AuthenticatedUser
from app.repositories.errors import NotFoundError


async def test_paper_lookup_is_scoped_to_authenticated_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id, paper_id = uuid4(), uuid4()
    user = cast(AuthenticatedUser, SimpleNamespace(id=user_id))
    session = cast(AsyncSession, object())
    lookup = AsyncMock(
        return_value=SimpleNamespace(id=paper_id, name="Second paper", schedule={"timezone": "UTC"})
    )
    monkeypatch.setattr(papers, "get_paper", lookup)
    result = await papers.get_owned_paper(paper_id, datetime.now(UTC), user, session)
    assert result.id == paper_id
    lookup.assert_awaited_once_with(session, user_id=user_id, profile_id=paper_id)


async def test_paper_lookup_does_not_hide_repository_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lookup = AsyncMock(side_effect=NotFoundError("paper"))
    monkeypatch.setattr(papers, "get_paper", lookup)
    with pytest.raises(NotFoundError):
        await papers.get_owned_paper(
            uuid4(),
            datetime.now(UTC),
            cast(AuthenticatedUser, SimpleNamespace(id=uuid4())),
            cast(AsyncSession, object()),
        )
