"""Archive search and reading time use the content actually printed."""

import json
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.support import make_user
from tests.test_edition_api import _auth_cookie

pytestmark = pytest.mark.slow
pytest_plugins = ["tests.test_edition_api"]


async def test_brief_is_the_printed_snapshot(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    paper = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="feed")
    _, version = await seed_item(
        session,
        user_id=user,
        source_id=source,
        external_id="brief",
        title="Unprinted full headline",
        url="https://example.test/brief",
        published_at=datetime(2026, 1, 1, tzinfo=UTC),
        payload={"body": [{"kind": "paragraph", "text": " ".join(["hidden"] * 1000)}]},
    )
    edition = await session.scalar(
        text(
            "INSERT INTO editions (profile_id,user_id,number,local_date,composed_at,"
            "trigger,status,frozen_layout,frozen_sources,composer_version)"
            " VALUES (:p,:u,1,'2026-01-01','2026-01-01T00:00:00Z',"
            "'manual','ready','{}','{}','test') RETURNING id"
        ),
        {"p": paper, "u": user},
    )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id,section_key,position,item_version_id,"
            "reasons,display,user_id) VALUES "
            "(:e,'front',0,:v,CAST(:reasons AS jsonb),CAST(:display AS jsonb),:u)"
        ),
        {
            "e": edition,
            "v": version,
            "u": user,
            "reasons": json.dumps([{"kind": "include", "code": "rank_top", "params": {}}]),
            "display": json.dumps(
                {"brief": {"headline": "Printed headline", "text": "Short text"}}
            ),
        },
    )
    await session.commit()
    await _auth_cookie(client, session, user)
    result = (await client.get("/v1/archive/editions", params={"q": "Printed headline"})).json()
    assert result["total"] == 1
    assert result["items"][0]["headline"] == "Printed headline"
    assert result["items"][0]["source"] is None
    assert result["items"][0]["reading_minutes"] == 1
    assert (await client.get("/v1/archive/editions", params={"q": "full headline"})).json()[
        "total"
    ] == 0
