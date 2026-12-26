"""The Library listing keeps this paper's link fields in both scope readings."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, make_source, reader

pytestmark = pytest.mark.slow


async def test_all_sources_keeps_this_papers_link_fields(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    await make_source(
        session,
        user_id=user_id,
        papers=(paper_id,),
        alias="linked",
        desk="Local",
        treatment="always_feature",
    )
    await make_source(session, user_id=user_id, papers=(), alias="loose")
    await session.commit()
    for params in ({}, {"all_sources": True}):
        listed = await client.get(f"/v1/papers/{paper_id}/library/sources", params=params)
        assert listed.status_code == 200, listed.text
        rows = {row["name"]: row for row in listed.json()["items"]}
        assert set(rows) == {"linked", "loose"}
        assert rows["linked"]["in_paper"] is True
        assert rows["linked"]["desk"] == "Local"
        assert rows["linked"]["treatment"] == "always_feature"
        assert rows["loose"]["in_paper"] is False
        assert rows["loose"]["desk"] is None
