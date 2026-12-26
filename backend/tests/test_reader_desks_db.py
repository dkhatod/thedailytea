"""Reader-owned sections against a real database and API.

The API round-trips a reader desk (name/parent/cloth) and refuses shapes the
service cannot honour; the database proves the pair — a child whose parent
names a desk of another paper violates the composite foreign key instead of
being silently repaired.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db import Database
from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, reader

pytestmark = pytest.mark.slow

READER = {
    "desk_id": "reader_blockbusters",
    "room": "usual",
    "hidden": False,
    "position": None,
    "name": "Blockbusters",
    "parent_desk_id": "news",
    "cloth": "wine",
}


async def test_reader_desk_round_trips_through_the_api(client, session) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    put = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {"desk_id": "news", "room": "usual", "hidden": False, "position": None},
                READER,
            ]
        },
    )
    assert put.status_code == 200, put.text
    desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    mine = next(d for d in desks if d["desk_id"] == "reader_blockbusters")
    assert mine["name"] == "Blockbusters"
    assert mine["parent"] == "news"
    assert mine["cloth"] == "wine"
    assert mine["stated"] is True

    cycle = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {**READER, "desk_id": "reader_a", "parent_desk_id": "reader_b"},
                {**READER, "desk_id": "reader_b", "parent_desk_id": "reader_a"},
            ]
        },
    )
    assert cycle.status_code == 422, cycle.text
    missing = await client.put(
        f"/v1/papers/{paper}/desks",
        json={"desks": [{**READER, "parent_desk_id": "reader_missing"}]},
    )
    assert missing.status_code == 422, missing.text

    await client.put(
        f"/v1/papers/{paper}/desks",
        json={"desks": [{"desk_id": "news", "room": "usual", "hidden": False, "position": None}]},
    )
    desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    assert all(d["desk_id"] != "reader_blockbusters" for d in desks)


async def test_a_reader_child_needs_its_style_parent_in_the_update(client, session) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    refused = await client.put(
        f"/v1/papers/{paper}/desks",
        json={"desks": [READER]},
    )
    assert refused.status_code == 422, refused.text
    desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    assert all(d["desk_id"] != "reader_blockbusters" for d in desks)


async def test_a_preserved_topic_choice_does_not_return_as_a_ghost_desk(client, session) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    await session.execute(
        text(
            "INSERT INTO paper_sections"
            " (paper_id, user_id, section_key, room, hidden)"
            " VALUES (:p, :u, 'topic-archaeology', 'usual', false)"
        ),
        {"p": paper, "u": user_id},
    )
    await session.commit()
    got = await client.get(f"/v1/papers/{paper}/desks")
    assert got.status_code == 200, got.text
    ids = {row["desk_id"] for row in got.json()["desks"]}
    assert "topic-archaeology" not in ids
    kept = await session.scalar(
        text(
            "SELECT count(*) FROM paper_sections"
            " WHERE paper_id = :p AND user_id = :u AND section_key = 'topic-archaeology'"
        ),
        {"p": paper, "u": user_id},
    )
    assert kept == 1


async def test_deleting_a_parent_section_detaches_its_child(
    client, session, database: Database
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    put = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {"desk_id": "news", "room": "usual", "hidden": False, "position": None},
                READER,
            ]
        },
    )
    assert put.status_code == 200, put.text
    async with database.session_factory() as s:
        await s.execute(
            text(
                "DELETE FROM paper_sections"
                " WHERE paper_id = :p AND user_id = :u AND section_key = 'news'"
            ),
            {"p": paper, "u": user_id},
        )
        await s.commit()
        parent = await s.scalar(
            text(
                "SELECT parent_section_key FROM paper_sections"
                " WHERE paper_id = :p AND user_id = :u AND section_key = 'reader_blockbusters'"
            ),
            {"p": paper, "u": user_id},
        )
    assert parent is None


async def test_a_child_cannot_hang_under_another_papers_desk(
    client, session, database: Database
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    other = await make_paper(session, user_id)
    await session.commit()
    put = await client.put(
        f"/v1/papers/{paper}/desks",
        json={"desks": [{"desk_id": "news", "room": "usual", "hidden": False, "position": None}]},
    )
    assert put.status_code == 200, put.text

    async with database.session_factory() as s:
        with pytest.raises(IntegrityError):
            await s.execute(
                text(
                    "INSERT INTO paper_sections"
                    " (paper_id, section_key, user_id, room, hidden, name, parent_section_key)"
                    " VALUES (:p, 'reader_child', :u, 'usual', false, 'Child', 'news')"
                ),
                {"p": other, "u": user_id},
            )
            await s.commit()
        await s.rollback()
        await s.execute(
            text(
                "INSERT INTO paper_sections"
                " (paper_id, section_key, user_id, room, hidden, name, parent_section_key)"
                " VALUES (:p, 'reader_child', :u, 'usual', false, 'Child', 'news')"
            ),
            {"p": paper, "u": user_id},
        )
        await s.commit()
