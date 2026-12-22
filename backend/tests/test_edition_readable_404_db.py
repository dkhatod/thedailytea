"""Stored editions the reader cannot render answer a plain 404 (ADR-0088 am.38).

Owner decision 4 of the 16 Dec cutover: no `unsupported_edition` contract. A row written by a
retired composer or an older curated schema is indistinguishable from an unknown id on the
detail, plan and cuts routes, so there is one error shape and no probe.
"""

from __future__ import annotations

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.support import make_user
from tests.test_edition_plan_api import auth, composed_edition

pytestmark = pytest.mark.slow


@pytest.mark.parametrize("version", ["4", "curated/1"])
async def test_an_edition_an_older_composer_wrote_is_a_plain_404(
    client: httpx.AsyncClient, session: AsyncSession, version: str
) -> None:
    """Detail, plan and cuts alike answer the same 404 as an unknown id."""
    user = await make_user(session)
    edition_id, _ = await composed_edition(session, user_id=user)
    await session.execute(
        text("UPDATE editions SET composer_version = :v WHERE id = :e"),
        {"v": version, "e": edition_id},
    )
    await session.commit()
    await auth(client, session, user)
    for suffix in ("", "/plan", "/cuts"):
        response = await client.get(f"/v1/editions/{edition_id}{suffix}")
        assert response.status_code == 404, (suffix, response.text)
        assert response.json()["code"] == "not_found", response.text
