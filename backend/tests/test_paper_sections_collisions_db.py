from __future__ import annotations

from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.paper_library_fixtures import client as client
from tests.paper_library_fixtures import make_paper, reader

pytestmark = pytest.mark.slow


def config_from_get(body: dict[str, Any]) -> dict[str, Any]:
    sections = []
    for row in body["sections"]:
        sections.append({key: value for key, value in row.items() if key != "origin"})
    return {
        "sections": sections,
        "routes": [
            {"source": r["source"], "section": r["section"], "relation": r["relation"]}
            for r in body["routes"]
        ],
        "graph": body["graph"],
    }


def custom(section_id: str, *, position: int = 100) -> dict[str, Any]:
    return {
        "id": section_id,
        "name": section_id.title(),
        "parent": None,
        "position": position,
        "hidden": False,
        "room": "usual",
        "priority": 0,
        "cap": None,
        "fallback": False,
        "intent": {"emphasis": "image_first"},
        "mode": "derived",
        "constraints": {},
    }


async def test_custom_section_id_in_reserved_desk_namespace_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    body = (await client.get(f"/v1/papers/{paper}/sections")).json()
    for reserved in ("reader_blockbusters", "topic-archaeology"):
        payload = config_from_get(body)
        payload["sections"].append(custom(reserved, position=100))
        saved = await client.put(f"/v1/papers/{paper}/sections", json=payload)
        assert saved.status_code == 422, saved.text
        assert saved.json()["code"] == "invalid_section_config"
        preview = await client.post(f"/v1/papers/{paper}/routing/preview", json={"config": payload})
        assert preview.status_code == 422, preview.text
        assert preview.json()["code"] == "invalid_section_config"
    created = await session.scalar(
        text(
            "SELECT count(*) FROM paper_sections WHERE paper_id = :p AND user_id = :u"
            " AND custom = true AND section_key = ANY(:keys)"
        ),
        {"p": paper, "u": user_id, "keys": ["reader_blockbusters", "topic-archaeology"]},
    )
    assert created == 0
    put = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {"desk_id": "news", "room": "usual", "hidden": False, "position": None},
                {
                    "desk_id": "reader_blockbusters",
                    "room": "usual",
                    "hidden": False,
                    "position": None,
                    "name": "Blockbusters",
                    "parent_desk_id": "news",
                    "cloth": "wine",
                },
            ]
        },
    )
    assert put.status_code == 200, put.text
    desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    mine = next(row for row in desks if row["desk_id"] == "reader_blockbusters")
    assert mine["stated"] is True and mine["cloth"] == "wine"


async def test_desk_choice_colliding_with_existing_custom_row_is_refused_before_write(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    paper = await make_paper(session, user_id)
    await session.commit()
    initial = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {
                    "desk_id": "news",
                    "room": "usual",
                    "hidden": False,
                    "position": None,
                    "cloth": "wine",
                }
            ]
        },
    )
    assert initial.status_code == 200, initial.text
    await session.execute(
        text(
            "INSERT INTO paper_sections"
            " (paper_id, user_id, section_key, room, hidden, position, name, custom)"
            " VALUES (:p, :u, 'reader_blockbusters', 'usual', false, 100, 'Collision', true)"
        ),
        {"p": paper, "u": user_id},
    )
    await session.commit()
    refused = await client.put(
        f"/v1/papers/{paper}/desks",
        json={
            "desks": [
                {"desk_id": "news", "room": "less", "hidden": False, "position": None},
                {"desk_id": "anime", "room": "usual", "hidden": False, "position": None},
                {
                    "desk_id": "reader_blockbusters",
                    "room": "usual",
                    "hidden": False,
                    "position": None,
                    "name": "Blockbusters",
                    "parent_desk_id": "news",
                    "cloth": "wine",
                },
            ]
        },
    )
    assert refused.status_code == 422, refused.text
    assert refused.json()["code"] == "invalid_desk_choice"
    desks = (await client.get(f"/v1/papers/{paper}/desks")).json()["desks"]
    assert all(row["desk_id"] != "reader_blockbusters" for row in desks)
    news = next(row for row in desks if row["desk_id"] == "news")
    anime = next(row for row in desks if row["desk_id"] == "anime")
    assert news["cloth"] == "wine" and news["room"] == "usual" and news["stated"] is True
    assert anime["stated"] is False
    kept = await session.scalar(
        text(
            "SELECT count(*) FROM paper_sections WHERE paper_id = :p AND user_id = :u"
            " AND section_key = 'reader_blockbusters' AND custom = true AND name = 'Collision'"
        ),
        {"p": paper, "u": user_id},
    )
    assert kept == 1
