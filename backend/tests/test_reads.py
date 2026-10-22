"""Read state: what of today's paper the reader has read (reader-rebuild-design.md Persistence).

**Written before the implementation** (TDD). Marked `slow`: real Postgres.

Contract under test:

- Read state is per edition, not per article forever: the same item may lead
  tomorrow's paper and reading it today must not mark tomorrow read.
- Marking is idempotent, and unmarking is allowed.
- An item that is not on that edition cannot be marked, and another reader's
  edition is 404 — never "forbidden".
- `item_reads` does not reference `item_versions`, so it is deliberately NOT in
  the retention registry: it dies with the edition rather than pinning text.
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
from app.core.retention import RETENTION_REGISTRY
from app.db import Database
from app.main import create_app
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
NOW = datetime(2026, 10, 18, 6, 0, tzinfo=UTC)
_CREATED: list[uuid.UUID] = []

_SWEEP = (
    "DELETE FROM item_reads WHERE user_id = ANY(:ids)",
    # `profile_item_seen` pins items, so it goes before them.
    "DELETE FROM profile_item_seen WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_cuts WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_items WHERE user_id = ANY(:ids)",
    "DELETE FROM editions WHERE user_id = ANY(:ids)",
    # A paper pins its owner, so it goes before the user.
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    # `profile_sources` pins sources, exactly as `profile_item_seen` pins items.
    "DELETE FROM profile_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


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
    # Sources have no cascade from users, so every table goes before the user.
    await session.rollback()
    if _CREATED:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": _CREATED})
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


async def _composed(session: AsyncSession, user_id: uuid.UUID) -> tuple[uuid.UUID, list[uuid.UUID]]:
    """A real composed edition and the item ids on it."""
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"r{uuid.uuid4().hex[:8]}",
        title="One story",
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    rows = await session.execute(
        text(
            "SELECT v.item_id FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :e ORDER BY ei.position"
        ),
        {"e": edition_id},
    )
    return edition_id, [row[0] for row in rows]


async def test_marking_read_is_idempotent_and_listable(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    assert items, "the composed edition should carry at least one item"

    first = await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    assert first.status_code == 204
    again = await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    assert again.status_code == 204

    listed = await client.get(f"/v1/editions/{edition_id}/reads")
    assert listed.status_code == 200
    assert listed.json()["items"] == [str(items[0])]


async def test_a_story_can_be_marked_unread_again(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})

    removed = await client.delete(f"/v1/editions/{edition_id}/reads/{items[0]}")
    assert removed.status_code == 204
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).json()["items"] == []


async def test_an_item_that_is_not_on_the_edition_cannot_be_marked(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, _items = await _composed(session, user_id)

    response = await client.post(
        f"/v1/editions/{edition_id}/reads", json={"item_id": str(uuid.uuid4())}
    )

    assert response.status_code == 404


async def test_another_readers_edition_is_not_there(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await _reader(client, session)
    edition_id, items = await _composed(session, first)

    client.cookies.clear()
    await _reader(client, session)

    assert (await client.get(f"/v1/editions/{edition_id}/reads")).status_code == 404
    marked = await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    assert marked.status_code == 404


async def test_read_state_requires_a_session(client: httpx.AsyncClient) -> None:
    edition_id = uuid.uuid4()
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).status_code == 401


def test_read_state_does_not_pin_item_versions() -> None:
    # It references items and editions, so it dies with the paper instead of
    # stopping retention from pruning text.
    assert "item_reads" not in RETENTION_REGISTRY
