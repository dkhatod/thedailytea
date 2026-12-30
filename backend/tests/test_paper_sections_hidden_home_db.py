"""Preview quarantines a stored home on a hidden section to More, like the edition (slow).

Proves deterministic routing's hidden-home fallback against the real API and paper pool without
growing the paper-sections suite past its size ceiling.
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import seed_item
from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, make_source, reader
from tests.test_curated_compose_db import NOW as CURATED_NOW
from tests.test_curated_compose_db import payload as rss_payload

pytestmark = pytest.mark.slow


async def test_preview_hidden_home_routes_to_residual_more_like_edition_placement(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    velvet_id = await make_source(
        session, user_id=user_id, papers=(paper,), alias="velvet", desk="long_reads"
    )
    verge_id = await make_source(
        session, user_id=user_id, papers=(paper,), alias="verge", desk="technology"
    )
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = ANY(:ids)"),
        {"ids": [velvet_id, verge_id]},
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=velvet_id,
        external_id="velvet-1",
        title="Notes on catch-up conversations",
        url="https://example.test/velvet",
        published_at=CURATED_NOW,
        payload=rss_payload("Notes on catch-up conversations"),
    )
    await session.commit()
    preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={})
    assert preview.status_code == 200, preview.text
    sections = {row["section"]: row for row in preview.json()["forecast"]["sections"]}
    assert sections["long_reads"]["hidden"] is True
    assert sections["long_reads"]["items"] == []
    assert sections["news"]["items"] == []
    assert sections["technology"]["items"] == []
    more = sections["more"]["items"]
    assert [item["title"] for item in more] == ["Notes on catch-up conversations"]
    reasons = [reason["code"] for reason in more[0]["reasons"]]
    assert "routing.home_hidden_fallback" in reasons
    assert "routing.section_hidden" in reasons
    assert "routing.home_ineligible" in reasons
    assert "routing.fallback" in reasons
