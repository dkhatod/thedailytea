"""Reading writes and published-edition reads: F4 replay, fence and ownership witnesses.

Marked `slow`: real Postgres and the real app. These prove the S2-F4 slice at the
consuming surface: a delayed old-generation write after Forget cannot resurrect
history (including across a concurrent forget and when generation is omitted), a
published edition and its plan wire stay byte-identical while reading/notes/highlights
write, a foreign account sees every reading row and published asset as 404 Problem,
and a foreign origin edition on capture is 404 rather than 422.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.repositories.reads import ReadRepository
from app.services.account_erase import erase_owned_rows
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_app import app_client
from tests.support import make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
_CREATED: list[uuid.UUID] = []


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database) as c:
        yield c
    await session.rollback()
    if _CREATED:
        await erase_owned_rows(session, user_ids=list(_CREATED))
        _CREATED.clear()
    await session.commit()


async def _reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session, username=f"t{uuid.uuid4().hex[:12]}", password="abcd")
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)
    _CREATED.append(user_id)
    return user_id


def _payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": "harbour sentence that matters here"},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 30},
        ],
        "image": {"url": "https://img.example/harbour.jpg"},
    }


async def _paper(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    await session.flush()
    return profile, source_id


async def _seed_story(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, index: int
) -> tuple[uuid.UUID, uuid.UUID]:
    return await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"replay-{index}",
        title=f"Harbour note {index}",
        url=f"https://example.test/replay-{index}",
        published_at=NOW - timedelta(hours=index),
        payload=_payload(f"Harbour note {index}"),
    )


async def _composed(
    session: AsyncSession, *, user_id: uuid.UUID, stories: int = 2
) -> tuple[uuid.UUID, uuid.UUID, list[dict[str, uuid.UUID]]]:
    profile, source_id = await _paper(session, user_id=user_id)
    for index in range(1, stories + 1):
        await _seed_story(session, user_id=user_id, source_id=source_id, index=index)
    await session.commit()
    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    rows = await session.execute(
        text(
            "SELECT v.item_id, v.id AS item_version_id FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :e AND ei.user_id = :u ORDER BY ei.position"
        ),
        {"e": edition_id, "u": user_id},
    )
    items = [
        {"item_id": row["item_id"], "item_version_id": row["item_version_id"]}
        for row in rows.mappings()
    ]
    assert len(items) >= 2, "the composed edition prints both seeded stories"
    return profile, edition_id, items


async def _row(
    session: AsyncSession, user_id: uuid.UUID, edition_id: uuid.UUID, item_id: uuid.UUID
) -> dict[str, object] | None:
    result = await session.execute(
        text(
            "SELECT read_at, seen_at, passed_at, depth_bp, dismissed_at FROM item_reads"
            " WHERE user_id = :u AND edition_id = :e AND item_id = :i"
        ),
        {"u": user_id, "e": edition_id, "i": item_id},
    )
    row = result.mappings().first()
    return dict(row) if row is not None else None


def _problem(response: httpx.Response, status: int, code: str) -> dict[str, object]:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == status
    assert body["code"] == code
    assert isinstance(body["category"], str) and body["category"]
    assert body["request_id"] == response.headers["x-request-id"]
    assert isinstance(body["retryable"], bool)
    return body


async def _published(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> tuple[str, list[str], list[str], list[tuple[object, ...]]]:
    edition = (
        await session.execute(
            text("SELECT row_to_json(e)::text FROM editions e WHERE e.id = :e AND e.user_id = :u"),
            {"e": edition_id, "u": user_id},
        )
    ).scalar_one()
    versions = (
        (
            await session.execute(
                text(
                    "SELECT row_to_json(v)::text FROM item_versions v"
                    " WHERE v.user_id = :u ORDER BY v.id"
                ),
                {"u": user_id},
            )
        )
        .scalars()
        .all()
    )
    members = (
        (
            await session.execute(
                text(
                    "SELECT row_to_json(ei)::text FROM edition_items ei"
                    " WHERE ei.edition_id = :e AND ei.user_id = :u ORDER BY ei.item_version_id"
                ),
                {"e": edition_id, "u": user_id},
            )
        )
        .scalars()
        .all()
    )
    wire = (
        await session.execute(
            text(
                "SELECT frame_id, page_n, md5(gzip), etag FROM edition_plan_wire"
                " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id, page_n"
            ),
            {"e": edition_id, "u": user_id},
        )
    ).all()
    return edition, list(versions), list(members), [tuple(row) for row in wire]


async def _immutable_detail(body: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in body.items()
        if key not in ("read_generation", "paper_generation")
    }


async def _printed_ids(client: httpx.AsyncClient) -> list[str]:
    response = await client.post("/v1/items/search", json={"query": "harbour"})
    assert response.status_code == 200, response.text
    return [row["item_id"] for row in response.json()["items"]]


async def test_a_delayed_old_generation_write_across_a_concurrent_forget_cannot_resurrect(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = await _reader(client, session)
    _profile, edition_id, items = await _composed(session, user_id=user_id)
    reached = asyncio.Event()
    release = asyncio.Event()
    original = ReadRepository.generation

    async def paused(self: ReadRepository, scope_key: str = "user") -> int:
        value = await original(self, scope_key)
        if scope_key == "user":
            reached.set()
            await release.wait()
        return value

    monkeypatch.setattr(ReadRepository, "generation", paused)
    write = asyncio.create_task(
        client.put(
            f"/v1/editions/{edition_id}/reads/{items[0]['item_id']}",
            json={
                "opened": True,
                "depth_bp": 8000,
                "generation": 0,
                "paper_generation": 0,
            },
        )
    )
    await asyncio.wait_for(reached.wait(), timeout=5)
    forget = asyncio.create_task(client.delete("/v1/reads"))
    await asyncio.wait({forget}, timeout=0.5)
    release.set()
    answers = await asyncio.gather(write, forget)
    assert [response.status_code for response in answers] == [204, 204]

    assert await _row(session, user_id, edition_id, items[0]["item_id"]) is None
    detail = (await client.get(f"/v1/editions/{edition_id}")).json()
    assert detail["read_generation"] == 1


async def test_a_write_without_generation_cannot_resurrect_after_forget(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    profile, edition_id, items = await _composed(session, user_id=user_id)
    first, second = items[0]["item_id"], items[1]["item_id"]

    assert (
        await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(first)})
    ).status_code == 204
    assert await _row(session, user_id, edition_id, first) is not None
    assert (await client.delete("/v1/reads")).status_code == 204
    assert await _row(session, user_id, edition_id, first) is None

    replay = await client.put(
        f"/v1/editions/{edition_id}/reads/{first}",
        json={"opened": True, "depth_bp": 9000},
    )
    assert replay.status_code == 204
    assert await _row(session, user_id, edition_id, first) is None

    fresh = await client.put(
        f"/v1/editions/{edition_id}/reads/{second}",
        json={"opened": True, "depth_bp": 1000, "generation": 1},
    )
    assert fresh.status_code == 204
    assert await _row(session, user_id, edition_id, second) is not None
    assert (await client.delete(f"/v1/profiles/{profile}/memory")).status_code == 204
    assert await _row(session, user_id, edition_id, second) is None

    paper_replay = await client.put(
        f"/v1/editions/{edition_id}/reads/{second}",
        json={"opened": True, "depth_bp": 9000, "generation": 1},
    )
    assert paper_replay.status_code == 204
    assert await _row(session, user_id, edition_id, second) is None


async def test_delayed_write_replay_leaves_published_edition_and_notebook_unchanged(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    _profile, edition_id, items = await _composed(session, user_id=user_id)
    first, second = items[0], items[1]
    before = await _published(session, user_id=user_id, edition_id=edition_id)
    detail_before = (await client.get(f"/v1/editions/{edition_id}")).json()
    cuts_before = await client.get(f"/v1/editions/{edition_id}/cuts")
    plan_before = await client.get(
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "gzip"},
    )
    printed_before = await _printed_ids(client)
    assert cuts_before.status_code == 200 and plan_before.status_code == 200

    note = await client.post("/v1/notes", json={"title": "Replay note", "body": "kept"})
    assert note.status_code == 201
    mark = await client.post(
        "/v1/highlights",
        json={
            "item_version_id": str(first["item_version_id"]),
            "block_index": 0,
            "start_offset": 0,
            "end_offset": 7,
            "quote": "harbour",
            "colour": "amber",
            "edition_id": str(edition_id),
        },
    )
    assert mark.status_code == 201, mark.text
    assert (
        await client.put(
            f"/v1/editions/{edition_id}/reads/{first['item_id']}",
            json={
                "opened": True,
                "depth_bp": 7000,
                "generation": 0,
                "paper_generation": 0,
            },
        )
    ).status_code == 204
    assert (await client.delete("/v1/reads")).status_code == 204

    delayed = await client.put(
        f"/v1/editions/{edition_id}/reads/{first['item_id']}",
        json={
            "opened": True,
            "depth_bp": 9000,
            "generation": 0,
            "paper_generation": 0,
        },
    )
    assert delayed.status_code == 204
    assert await _row(session, user_id, edition_id, first["item_id"]) is None

    detail_after = await client.get(f"/v1/editions/{edition_id}")
    body_after = detail_after.json()
    assert detail_before["read_generation"] == 0
    assert body_after["read_generation"] == 1
    assert await _immutable_detail(detail_before) == await _immutable_detail(body_after)
    printed_after = await _printed_ids(client)
    assert printed_after == printed_before

    cuts_after = await client.get(f"/v1/editions/{edition_id}/cuts")
    plan_after = await client.get(
        f"/v1/editions/{edition_id}/plan/wire",
        params={"frame": "a4", "encoding": "gzip"},
    )
    assert cuts_after.content == cuts_before.content
    assert cuts_after.headers["etag"] == cuts_before.headers["etag"]
    assert plan_after.content == plan_before.content
    assert plan_after.headers["etag"] == plan_before.headers["etag"]
    assert await _published(session, user_id=user_id, edition_id=edition_id) == before
    assert (await client.get(f"/v1/notes/{note.json()['id']}")).status_code == 200
    assert (await client.get(f"/v1/items/{first['item_version_id']}/highlights")).status_code == 200

    fresh = await client.put(
        f"/v1/editions/{edition_id}/reads/{second['item_id']}",
        json={
            "seen": True,
            "generation": body_after["read_generation"],
            "paper_generation": body_after["paper_generation"],
        },
    )
    assert fresh.status_code == 204
    assert await _row(session, user_id, edition_id, second["item_id"]) is not None


async def test_reading_notes_highlights_and_assets_are_foreign_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await _reader(client, session)
    _profile, edition_id, items = await _composed(session, user_id=owner)
    item, version = items[0]["item_id"], items[0]["item_version_id"]
    note = (await client.post("/v1/notes", json={"title": "Owner note"})).json()
    mark = (
        await client.post(
            "/v1/highlights",
            json={
                "item_version_id": str(version),
                "block_index": 0,
                "start_offset": 0,
                "end_offset": 7,
                "quote": "harbour",
                "edition_id": str(edition_id),
            },
        )
    ).json()
    assert (
        await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(item)})
    ).status_code == 204

    client.cookies.clear()
    stranger = await _reader(client, session)
    assert stranger != owner

    for path in (
        f"/v1/editions/{edition_id}",
        f"/v1/editions/{edition_id}/cuts",
        f"/v1/editions/{edition_id}/plan",
        f"/v1/editions/{edition_id}/plan/wire",
        f"/v1/editions/{edition_id}/reads",
        f"/v1/profiles/{_profile}/editions/by-number/1",
        f"/v1/item-versions/{version}",
        f"/v1/items/{item}/latest-version",
        f"/v1/items/{version}/highlights",
        f"/v1/notes/{note['id']}",
        f"/v1/notes/{note['id']}/kept",
    ):
        _problem(await client.get(path), 404, "not_found")

    _problem(
        await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(item)}),
        404,
        "not_found",
    )
    _problem(
        await client.put(
            f"/v1/editions/{edition_id}/reads/{item}",
            json={"opened": True, "depth_bp": 5000},
        ),
        404,
        "not_found",
    )
    _problem(await client.delete(f"/v1/editions/{edition_id}/reads/{item}"), 404, "not_found")
    _problem(
        await client.get(
            f"/v1/items/{item}/picture",
            params={"url": "https://img.example/harbour.jpg", "width": 480},
        ),
        404,
        "not_found",
    )
    _problem(
        await client.patch(f"/v1/highlights/{mark['id']}", json={"note": "x"}),
        404,
        "not_found",
    )
    _problem(await client.delete(f"/v1/highlights/{mark['id']}"), 404, "not_found")
    _problem(await client.put(f"/v1/notes/{note['id']}/marks/{mark['id']}"), 404, "not_found")
    _problem(
        await client.patch(f"/v1/notes/{note['id']}", json={"title": "Stolen"}),
        404,
        "not_found",
    )
    _problem(await client.delete(f"/v1/notes/{note['id']}"), 404, "not_found")
    assert await _printed_ids(client) == []
    validation = await client.put(
        f"/v1/editions/{edition_id}/reads/{item}",
        json={"opened": True, "depth_bp": 10001},
    )
    _problem(validation, 422, "validation_error")


async def test_a_foreign_origin_edition_is_404_not_422(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await _reader(client, session)
    _profile, foreign_edition, _items = await _composed(session, user_id=owner)

    client.cookies.clear()
    stranger = await _reader(client, session)
    _paper_id, source_id = await _paper(session, user_id=stranger)
    _item_id, version_id = await seed_item(
        session,
        user_id=stranger,
        source_id=source_id,
        external_id="stranger-story",
        title="Stranger harbour",
        url="https://example.test/stranger",
        published_at=NOW,
        payload=_payload("Stranger harbour"),
    )
    await session.commit()

    response = await client.post(
        "/v1/highlights",
        json={
            "item_version_id": str(version_id),
            "block_index": 0,
            "start_offset": 0,
            "end_offset": 7,
            "quote": "harbour",
            "edition_id": str(foreign_edition),
        },
    )
    _problem(response, 404, "not_found")
    rows = await session.execute(
        text("SELECT count(*) FROM item_highlights WHERE user_id = :u"), {"u": stranger}
    )
    assert rows.scalar_one() == 0
