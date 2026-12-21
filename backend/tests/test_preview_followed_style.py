"""The preview reads the paper's followed sources once per request."""

from __future__ import annotations

from typing import cast

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.auth.service import AuthenticatedUser
from app.services import curated_preview
from tests.preview_fixtures import curated_paper
from tests.support import make_user

pytestmark = pytest.mark.slow


async def test_a_preview_reads_the_papers_followed_sources_once(session: AsyncSession) -> None:
    """The preview and the run share one followed-source read per request.

    The preview validates a fullest desk and states each fill line from the followed
    style; the run cuts the pages from the same style. Reading the profile's sources
    twice costs a second statement for an answer the request already holds.
    """
    user_id = await make_user(session)
    profile_id = await curated_paper(session, user_id)
    user = AuthenticatedUser(id=user_id, username="reader", role="reader")
    engine = cast("AsyncEngine", session.bind).sync_engine
    reads: list[str] = []

    def count(conn, cursor, statement, parameters, context, executemany) -> None:
        if "FROM profile_sources ps" in statement and "source_runs" in statement:
            reads.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        response = await curated_preview.preview(
            session=session,
            user=user,
            profile_id=profile_id,
            draft=None,
            mode="today",
            section=None,
        )
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert response.status_code == 200
    assert len(reads) == 1
