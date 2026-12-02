"""Archive discovery reads only owned, printed snapshots."""

from __future__ import annotations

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


async def test_archive_isolation_search_dates_and_pagination(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    other = await make_user(session)
    paper = await seed_profile(session, user_id=owner)
    foreign_paper = await seed_profile(session, user_id=other)
    source = await seed_source(session, user_id=owner, alias="news")
    _, version = await seed_item(
        session,
        user_id=owner,
        source_id=source,
        external_id="printed",
        title="A 100% story",
        url="https://example.test/printed",
        published_at=datetime(2026, 1, 1, tzinfo=UTC),
        payload={"body": [{"kind": "paragraph", "text": " ".join(["word"] * 201)}]},
    )
    await seed_item(
        session,
        user_id=owner,
        source_id=source,
        external_id="unprinted",
        title="Secret unprinted",
        url="https://example.test/unprinted",
        published_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    ids = []
    for profile, user, number, when in [
        (paper, owner, 1, datetime(2026, 1, 31, 23, 59, tzinfo=UTC)),
        (paper, owner, 2, datetime(2026, 2, 1, tzinfo=UTC)),
        (paper, owner, 3, datetime(2026, 2, 1, tzinfo=UTC)),
        (foreign_paper, other, 1, datetime(2026, 3, 1, tzinfo=UTC)),
    ]:
        edition = await session.scalar(
            text(
                "INSERT INTO editions (profile_id,user_id,number,local_date,composed_at,"
                "trigger,status,frozen_layout,frozen_sources,composer_version)"
                " VALUES (:p,:u,:n,:d,:t,'manual','ready','{}',CAST(:s AS jsonb),'test')"
                " RETURNING id"
            ),
            {
                "p": profile,
                "u": user,
                "n": number,
                "d": when.date(),
                "t": when,
                "s": json.dumps({"news": {"name": "Frozen News"}}),
            },
        )
        ids.append(edition)
    for part, section in enumerate(("a", "b"), start=1):
        await session.execute(
            text(
                "INSERT INTO edition_items "
                "(edition_id,section_key,position,item_version_id,reasons,user_id,part,parts,"
                "block_start,block_end)"
                " VALUES (:e,:s,0,:v,CAST(:r AS jsonb),:u,:part,2,0,0)"
            ),
            {
                "e": ids[1],
                "s": section,
                "v": version,
                "u": owner,
                "part": part,
                "r": json.dumps(
                    [{"kind": "include", "code": "matched_feed", "params": {"alias": "news"}}]
                ),
            },
        )
    await session.commit()
    await _auth_cookie(client, session, owner)

    papers = (await client.get("/v1/archive/papers")).json()["items"]
    assert [p["id"] for p in papers] == [str(paper)]
    assert papers[0]["accent"] and papers[0]["style"]
    months = (await client.get("/v1/archive/months")).json()
    assert months == {
        "total": 3,
        "months": [{"month": "2026-02", "count": 2}, {"month": "2026-01", "count": 1}],
    }
    result = (await client.get("/v1/archive/editions", params={"q": "100%"})).json()
    assert result["total"] == 1
    assert result["items"][0]["id"] == str(ids[1])
    assert result["items"][0]["item_count"] == 1
    assert result["items"][0]["headline"] == "A 100% story"
    assert result["items"][0]["source"] == "Frozen News"
    assert result["items"][0]["reading_minutes"] == 2
    assert (await client.get("/v1/archive/editions", params={"q": "unprinted"})).json()[
        "total"
    ] == 0
    assert (await client.get("/v1/archive/editions", params={"q": "frozen news"})).json()[
        "total"
    ] == 1
    assert (await client.get("/v1/archive/editions", params={"q": "100_"})).json()["total"] == 0
    params = {"start": "2026-02-01", "end": "2026-03-01", "limit": 1}
    first = (await client.get("/v1/archive/editions", params=params)).json()
    second = (
        await client.get("/v1/archive/editions", params={**params, "cursor": first["next_cursor"]})
    ).json()
    assert first["total"] == second["total"] == 2
    assert {first["items"][0]["id"], second["items"][0]["id"]} == {str(ids[1]), str(ids[2])}
    assert second["next_cursor"] is None
    assert (
        await client.get("/v1/archive/editions", params={"cursor": first["next_cursor"]})
    ).status_code == 400
    assert (
        await client.get("/v1/archive/editions", params={"paper_id": str(foreign_paper)})
    ).json()["total"] == 0
    assert (await client.get("/v1/archive/editions", params={"limit": 101})).status_code == 422
    assert (
        await client.get("/v1/archive/editions", params={"cursor": "not-a-cursor"})
    ).status_code == 400
    empty = await client.get("/v1/archive/editions", params={"start": "2027-01-01"})
    assert empty.json() == {"items": [], "next_cursor": None, "total": 0}
    client.cookies.clear()
    assert (await client.get("/v1/archive/months")).status_code == 401
