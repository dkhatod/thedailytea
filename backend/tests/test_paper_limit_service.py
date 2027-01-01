"""The service-level per-user paper limit and its coded refusal."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import reader

pytestmark = pytest.mark.slow


async def test_create_paper_limit_is_enforced_by_the_service(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The max_profiles_per_user parameter: at the limit, creation refuses with
    a coded 422 instead of minting paper n+1."""
    from app.services.papers import PaperCreateError, create_paper, get_or_create_default

    user_id = await reader(client, session)
    now = (await session.execute(text("SELECT now()"))).scalar_one()
    await get_or_create_default(session, user_id=user_id, now=now)
    await session.commit()
    try:
        await create_paper(session, user_id=user_id, name="One too many", max_papers=1, now=now)
        raise AssertionError("second paper accepted past the limit")
    except PaperCreateError as error:
        assert error.code == "paper_limit"
        assert error.http_status == 422
