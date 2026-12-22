"""The desks one paper shows: GET and PUT /v1/profiles/{id}/desks.

A desk reports the sources its paper printed in the latest edition, a followed
topic files its own desk on the paper that follows it, and a listening source is
named from the edition that printed it. Composed through the real curator, so
each case seeds material and reads the plan it produced.
"""

from __future__ import annotations

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import ComposeService
from tests.compose_fixtures import seed_item
from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, reader

pytestmark = pytest.mark.slow


async def test_sections_report_sources_printed_in_this_papers_latest_edition(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from tests.test_curated_compose_db import NOW as CURATED_NOW
    from tests.test_curated_compose_db import paper as curated_paper

    user_id = await reader(client, session)
    paper = await curated_paper(session, user_id=user_id)
    other = await make_paper(session, user_id)
    await session.execute(
        text(
            "UPDATE sources SET name = 'Printed Publication' WHERE user_id = :u AND name = 'alpha'"
        ),
        {"u": user_id},
    )
    await session.commit()
    await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    response = await client.get(f"/v1/profiles/{paper}/desks")
    assert response.status_code == 200, response.text
    assert any("Printed Publication" in desk["recent_sources"] for desk in response.json()["desks"])
    untouched = await client.get(f"/v1/profiles/{other}/desks")
    assert untouched.status_code == 200, untouched.text
    assert all(not desk["recent_sources"] for desk in untouched.json()["desks"])


async def test_followed_topic_creates_a_desk_only_for_its_paper_and_composes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from tests.test_curated_compose_db import NOW as CURATED_NOW
    from tests.test_curated_compose_db import paper as curated_paper

    user_id = await reader(client, session)
    paper = await curated_paper(session, user_id=user_id, items=0)
    other = await make_paper(session, user_id)
    await session.commit()
    saved = await client.put(
        f"/v1/profiles/{paper}/desks",
        json={"desks": [{"desk_id": "anime", "position": 0}, {"desk_id": "news", "position": 1}]},
    )
    assert saved.status_code == 200, saved.text
    source = await session.scalar(
        text("SELECT id FROM sources WHERE user_id = :u AND name = 'alpha'"), {"u": user_id}
    )
    assert source is not None
    await session.execute(
        text(
            "UPDATE sources SET plugin_id = 'google_news', config = CAST(:c AS jsonb) "
            "WHERE id = :s AND user_id = :u"
        ),
        {"s": source, "u": user_id, "c": '{"feed":"search:archaeology"}'},
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source,
        external_id="archaeology-1",
        title="Archaeologists uncover a Roman harbour",
        url="https://example.org/archaeology",
        published_at=CURATED_NOW,
        payload={
            "title": "Archaeologists uncover a Roman harbour",
            "url": "https://example.org/archaeology",
            "summary": "A harbour emerged from the sand.",
            "topics": ["archaeology"],
        },
    )
    await session.commit()
    before = await client.get(f"/v1/profiles/{paper}/desks")
    untouched = await client.get(f"/v1/profiles/{other}/desks")
    assert before.status_code == untouched.status_code == 200
    assert "topic-archaeology" in {row["desk_id"] for row in before.json()["desks"]}
    assert "topic-archaeology" not in {row["desk_id"] for row in untouched.json()["desks"]}
    assert "world" not in {row["desk_id"] for row in before.json()["desks"]}
    edition = await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    plan = await session.scalar(
        text(
            "SELECT composer_plan FROM editions WHERE id = :e AND user_id = :u AND profile_id = :p"
        ),
        {"e": edition, "u": user_id, "p": paper},
    )
    desks = plan["editorial"]["desks"]
    assert any(row["desk_id"] == "topic-archaeology" and row["item_ids"] for row in desks)
    ids = [row["desk_id"] for row in desks]
    assert ids.index("anime") < ids.index("news") < ids.index("topic-archaeology")


async def test_listening_names_automatically_filed_source_from_its_last_edition(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    from tests.test_curated_compose_db import NOW as CURATED_NOW
    from tests.test_curated_compose_db import paper as curated_paper

    user_id = await reader(client, session)
    paper = await curated_paper(session, user_id=user_id)
    await session.execute(
        text("UPDATE sources SET name = 'Switched On Pop' WHERE user_id = :u AND name = 'alpha'"),
        {"u": user_id},
    )
    await session.commit()
    await ComposeService(session).compose(paper, now=CURATED_NOW, trigger="manual")
    await session.commit()
    response = await client.get(f"/v1/profiles/{paper}/desks")
    assert response.status_code == 200, response.text
    listening = next(desk for desk in response.json()["desks"] if desk["desk_id"] == "listening")
    assert "Switched On Pop" in listening["recent_sources"]
