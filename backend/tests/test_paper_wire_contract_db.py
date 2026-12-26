"""The DB-backed clean paper wire witness: old paths and fields are refused.

No alias: an authenticated caller gets 404 on /v1/profiles paths, and the
old profile_id request field is a 422 that writes nothing.
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, reader

pytestmark = pytest.mark.slow


async def test_profiles_wire_is_refused_without_an_alias_or_a_write(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper_id = await make_paper(session, user_id)
    await session.commit()
    old_paths = ("/v1/profiles", f"/v1/profiles/{paper_id}", "/v1/profiles/default")
    for path in old_paths:
        stale = await client.get(path)
        assert stale.status_code == 404, (path, stale.status_code, stale.text)
    before = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    refused = await client.post(
        "/v1/sources/feed",
        json={
            "url": "https://example.org/stale-field.xml",
            "profile_id": str(paper_id),
            "verify": False,
        },
    )
    assert refused.status_code == 422, refused.text
    after = await session.scalar(
        text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user_id}
    )
    assert after == before
