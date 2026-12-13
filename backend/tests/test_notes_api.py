"""Notes and kept material over HTTP (ADR-0025, docs/auth-and-api.md).

Marked `slow`: real Postgres, a real session cookie, the real app.

Contract under test:

- A note is created, listed, renamed, and deleted through `/v1/notes`.
- A blank or whitespace-only title is a 422 at the edge; a duplicate title is a
  409 with `title_taken`, because the reader can resolve that one.
- Another reader's note answers 404 on every path. There is no user id in a path,
  so no request can even name one.
- Keeping is `PUT`: twice is one keep, and the answer is 204 both times. Releasing
  is `DELETE`, and releasing something not kept is a 404.
- Unauthenticated access is 401 on every route.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from tests.compose_fixtures import seed_item, seed_source
from tests.support import app_settings, make_user, sweep_users

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
_CREATED: list[uuid.UUID] = []


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    # Requests commit, so the rows outlive the session: sweep explicitly.
    await session.rollback()
    await sweep_users(session, _CREATED)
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


async def _material(session: AsyncSession, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """One article with a version, and one mark on it. Returns (item_id, mark_id)."""
    source_id = await seed_source(session, user_id=user_id, alias=f"s{uuid.uuid4().hex[:8]}")
    item_id, version_id = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"n{uuid.uuid4().hex[:8]}",
        title="An article worth keeping",
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=datetime.now(UTC) - timedelta(hours=1),
    )
    mark = await session.execute(
        text(
            "INSERT INTO item_highlights"
            " (user_id, item_version_id, block_index, start_offset, end_offset, quote, colour)"
            " VALUES (:u, :v, 0, 0, 11, 'Kept words', 'amber') RETURNING id"
        ),
        {"u": user_id, "v": version_id},
    )
    await session.commit()
    return item_id, mark.scalar_one()


async def test_a_note_is_created_listed_and_renamed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)

    created = await client.post("/v1/notes", json={"title": "  Attention  needs an ending "})
    assert created.status_code == 201
    note = created.json()
    # The edge normalises: one line, no doubled spaces.
    assert note["title"] == "Attention needs an ending"
    assert note["body"] == ""

    listed = await client.get("/v1/notes")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()["items"]] == [note["id"]]

    renamed = await client.patch(f"/v1/notes/{note['id']}", json={"title": "An ending"})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "An ending"
    assert (await client.get(f"/v1/notes/{note['id']}")).json()["title"] == "An ending"


async def test_a_note_needs_a_session(client: httpx.AsyncClient) -> None:
    for method, path in (
        ("get", "/v1/notes"),
        ("post", "/v1/notes"),
        ("get", f"/v1/notes/{uuid.uuid4()}"),
        ("patch", f"/v1/notes/{uuid.uuid4()}"),
        ("delete", f"/v1/notes/{uuid.uuid4()}"),
    ):
        response = await client.request(method, path, json={"title": "No session"})
        assert response.status_code == 401, path


async def test_a_blank_title_is_rejected_at_the_edge(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)

    response = await client.post("/v1/notes", json={"title": "   "})

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_a_duplicate_title_is_a_409(client: httpx.AsyncClient, session: AsyncSession) -> None:
    await _reader(client, session)
    first = await client.post("/v1/notes", json={"title": "Walking"})
    assert first.status_code == 201

    second = await client.post("/v1/notes", json={"title": "Walking"})

    assert second.status_code == 409
    assert second.json()["code"] == "title_taken"
    # The first note is untouched, and the request that failed left no row behind.
    assert [row["title"] for row in (await client.get("/v1/notes")).json()["items"]] == ["Walking"]


async def test_deleting_a_note_answers_204_then_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    note = (await client.post("/v1/notes", json={"title": "Temporary"})).json()

    assert (await client.delete(f"/v1/notes/{note['id']}")).status_code == 204
    assert (await client.get(f"/v1/notes/{note['id']}")).status_code == 404
    assert (await client.delete(f"/v1/notes/{note['id']}")).status_code == 404


async def test_another_readers_note_is_404_on_every_path(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    note = (await client.post("/v1/notes", json={"title": "Mine"})).json()

    # A second reader, in the same database, with their own session.
    await _reader(client, session)

    for method, path, body in (
        ("get", f"/v1/notes/{note['id']}", None),
        ("patch", f"/v1/notes/{note['id']}", {"title": "Stolen"}),
        ("delete", f"/v1/notes/{note['id']}", None),
        ("get", f"/v1/notes/{note['id']}/kept", None),
    ):
        response = await client.request(method, path, json=body)
        assert response.status_code == 404, path
    assert (await client.get("/v1/notes")).json()["items"] == []


async def test_a_mark_is_kept_twice_and_released(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    _item_id, mark_id = await _material(session, user_id)
    note = (await client.post("/v1/notes", json={"title": "Keeping"})).json()

    first = await client.put(f"/v1/notes/{note['id']}/marks/{mark_id}")
    again = await client.put(f"/v1/notes/{note['id']}/marks/{mark_id}")
    # Pressing the button twice is not a failure and not a second pin.
    assert (first.status_code, again.status_code) == (204, 204)

    kept = await client.get(f"/v1/notes/{note['id']}/kept")
    assert kept.status_code == 200
    body = kept.json()
    assert body["sources"] == []
    assert [mark["highlight_id"] for mark in body["marks"]] == [str(mark_id)]
    # Joined content: the notebook draws the quote without asking again.
    assert body["marks"][0]["quote"] == "Kept words"
    assert body["marks"][0]["item_title"] == "An article worth keeping"

    assert (await client.delete(f"/v1/notes/{note['id']}/marks/{mark_id}")).status_code == 204
    assert (await client.get(f"/v1/notes/{note['id']}/kept")).json()["marks"] == []
    # Releasing what is not kept says so.
    assert (await client.delete(f"/v1/notes/{note['id']}/marks/{mark_id}")).status_code == 404


async def test_a_source_is_kept_and_released(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    item_id, _mark_id = await _material(session, user_id)
    note = (await client.post("/v1/notes", json={"title": "Working from"})).json()

    assert (await client.put(f"/v1/notes/{note['id']}/sources/{item_id}")).status_code == 204
    kept = (await client.get(f"/v1/notes/{note['id']}/kept")).json()
    assert [source["item_id"] for source in kept["sources"]] == [str(item_id)]
    assert kept["sources"][0]["item_title"] == "An article worth keeping"

    assert (await client.delete(f"/v1/notes/{note['id']}/sources/{item_id}")).status_code == 204
    assert (await client.get(f"/v1/notes/{note['id']}/kept")).json()["sources"] == []


async def test_kept_source_matches_catalog_and_latest_version_when_fetch_times_tie(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    source_id = await seed_source(session, user_id=user_id, alias="Tie journal")
    item_id, _ = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="tied-versions",
        title="Older fetch",
        url="https://example.invalid/older",
        published_at=None,
    )
    timestamp = datetime.now(UTC) + timedelta(days=1)
    for version_id, title, url in [
        (uuid.UUID(int=1), "First tied version", "https://example.invalid/first"),
        (uuid.UUID(int=2), "Latest tied version", "https://example.invalid/latest"),
    ]:
        await session.execute(
            text(
                "INSERT INTO item_versions"
                " (id, item_id, user_id, type, schema_version, title, url, payload,"
                " content_hash, content_hash_version, fetched_at, revision)"
                " VALUES (:id, :item, :user, 'article', 1, :title, :url, '{}'::jsonb,"
                " :hash, 1, :fetched_at,"
                " (SELECT COALESCE(MAX(revision), 0) + 1 FROM item_versions"
                "  WHERE item_id = :item AND user_id = :user))"
            ),
            {
                "id": version_id,
                "item": item_id,
                "user": user_id,
                "title": title,
                "url": url,
                "hash": version_id.bytes * 2,
                "fetched_at": timestamp,
            },
        )
    await session.commit()

    # The pool, not the printed set: this case is about latest-version identity.
    catalog = await client.post("/v1/items/search", json={"seen_only": False})
    assert catalog.status_code == 200
    result = catalog.json()["items"][0]
    assert result["item_version_id"] == str(uuid.UUID(int=2))
    assert result["title"] == "Latest tied version"
    latest = await client.get(f"/v1/items/{item_id}/latest-version")
    assert latest.status_code == 200
    assert latest.json()["item_version_id"] == result["item_version_id"]
    assert latest.json()["title"] == result["title"]
    assert latest.json()["url"] == result["url"]

    note = (await client.post("/v1/notes", json={"title": "Tied source"})).json()
    assert (await client.put(f"/v1/notes/{note['id']}/sources/{item_id}")).status_code == 204
    kept = await client.get(f"/v1/notes/{note['id']}/kept")
    assert kept.status_code == 200
    assert kept.json()["sources"] == [
        {"item_id": str(item_id), "item_title": result["title"], "item_url": result["url"]}
    ]


async def test_keeping_into_another_readers_note_is_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    note = (await client.post("/v1/notes", json={"title": "Mine"})).json()

    stranger = await _reader(client, session)
    item_id, mark_id = await _material(session, stranger)

    # The stranger is now the signed-in reader. They cannot push their own
    # material into my note, and the answer does not distinguish "not yours"
    # from "not there".
    assert (await client.put(f"/v1/notes/{note['id']}/marks/{mark_id}")).status_code == 404
    assert (await client.put(f"/v1/notes/{note['id']}/sources/{item_id}")).status_code == 404


async def test_a_comment_is_set_aside_and_brought_back(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Set-aside is PUT/DELETE beside the pins, and the kept read reports it."""
    user_id = await _reader(client, session)
    _item_id, mark_id = await _material(session, user_id)
    note = (await client.post("/v1/notes", json={"title": "Aside over HTTP"})).json()

    # Setting aside twice is one judgment.
    for _ in range(2):
        assert (await client.put(f"/v1/notes/{note['id']}/aside/{mark_id}")).status_code == 204

    body = (await client.get(f"/v1/notes/{note['id']}/kept")).json()
    assert body["aside"] == [str(mark_id)]
    # A set-aside comment is not a pin.
    assert body["marks"] == []

    assert (await client.delete(f"/v1/notes/{note['id']}/aside/{mark_id}")).status_code == 204
    assert (await client.get(f"/v1/notes/{note['id']}/kept")).json()["aside"] == []
    # Bringing back what is not set aside says so.
    assert (await client.delete(f"/v1/notes/{note['id']}/aside/{mark_id}")).status_code == 404


async def test_set_aside_into_another_readers_note_is_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    # My session stays in the cookie; the stranger's rows are seeded directly.
    user_id = await _reader(client, session)
    _item_id, _mark_id = await _material(session, user_id)
    stranger = await make_user(session, username=f"t{uuid.uuid4().hex[:12]}", password="abcd")
    _CREATED.append(stranger)
    _other_item, other_mark = await _material(session, stranger)
    note = (await client.post("/v1/notes", json={"title": "Mine aside"})).json()

    # Another reader's mark may not enter my note; the database refuses it.
    assert (await client.put(f"/v1/notes/{note['id']}/aside/{other_mark}")).status_code == 404
    assert (await client.get(f"/v1/notes/{note['id']}/kept")).json()["aside"] == []
