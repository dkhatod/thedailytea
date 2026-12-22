"""Foreign account and session rows answer 404 NotFound, never 403."""

import uuid
from unittest.mock import AsyncMock

import pytest

from app.repositories.account import AccountRepository
from app.repositories.errors import NotFoundError
from app.repositories.sessions import SessionRepository


class _NoRow:
    def mappings(self):
        return self

    def first(self):
        return None


async def test_foreign_account_and_session_reads_are_not_found_never_forbidden():
    session = AsyncMock()
    session.execute.return_value = _NoRow()
    for call in (
        AccountRepository(session, user_id=uuid.uuid4()).get(),
        SessionRepository(session, user_id=uuid.uuid4()).get(uuid.uuid4()),
    ):
        with pytest.raises(NotFoundError) as caught:
            await call
        assert caught.value.code == "not_found"
        assert caught.value.http_status == 404
        assert caught.value.resource in {"account", "session"}
