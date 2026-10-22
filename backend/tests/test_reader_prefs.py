"""The reader's saved settings (docs/reader-rebuild-design.md (Persistence), ADR-0014).

**Written before the implementation** (TDD). Marked `slow`: the routes read and
write through a real Postgres.

Contract under test:

- A reader who has never saved anything gets the defaults, not a 404.
- Settings are one record per user: saving twice replaces, never duplicates.
- One reader's settings are not another's. There is no id in the URL, so the
  scope is the session and the test proves the rows do not leak.
- Values outside the closed sets are rejected at the edge, not stored.
- Unauthenticated requests are 401.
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
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
DEFAULTS = {"pace": "paper", "pages": 2, "text_size_px": 17.0, "turn": "slide", "motion": "auto"}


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
    await session.execute(
        text("DELETE FROM users WHERE username LIKE 't%' AND username ~ '^t[0-9a-f]{12}$'")
    )
    await session.commit()


async def _reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    """A user with a live session cookie, minted the way login does."""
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
    return user_id


async def test_a_reader_who_never_saved_gets_the_defaults(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)

    response = await client.get("/v1/reader/prefs")

    assert response.status_code == 200
    assert response.json() == DEFAULTS
    # Reading defaults must not create a row: a paper you opened is not a
    # preference you set.
    stored = await session.execute(text("SELECT count(*) FROM reader_prefs"))
    assert stored.scalar_one() == 0


async def test_a_reader_can_save_and_read_back_their_prefs(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    saved = {
        "pace": "magazine",
        "pages": 1,
        "text_size_px": 20.0,
        "turn": "none",
        "motion": "reduce",
    }

    put = await client.put("/v1/reader/prefs", json=saved)
    assert put.status_code == 200
    assert put.json() == saved
    assert (await client.get("/v1/reader/prefs")).json() == saved


async def test_saving_twice_replaces_rather_than_duplicates(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    await client.put("/v1/reader/prefs", json={**DEFAULTS, "pages": 1})
    await client.put("/v1/reader/prefs", json={**DEFAULTS, "pace": "magazine"})

    assert (await client.get("/v1/reader/prefs")).json() == {**DEFAULTS, "pace": "magazine"}
    rows = await session.execute(
        text("SELECT count(*) FROM reader_prefs WHERE user_id = :u"), {"u": user_id}
    )
    assert rows.scalar_one() == 1


async def test_one_readers_settings_are_not_anothers(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    await client.put("/v1/reader/prefs", json={**DEFAULTS, "pace": "magazine", "pages": 1})

    # A second reader on the same instance gets their own defaults.
    client.cookies.clear()
    await _reader(client, session)

    assert (await client.get("/v1/reader/prefs")).json() == DEFAULTS


@pytest.mark.parametrize(
    "payload",
    [
        {"pace": "column"},
        {"pages": 3},
        {"pages": 0},
        {"text_size_px": 9},
        {"text_size_px": 40},
        {"turn": "curl"},
        {"motion": "spin"},
    ],
)
async def test_a_value_outside_the_closed_sets_is_rejected(
    client: httpx.AsyncClient, session: AsyncSession, payload: dict[str, object]
) -> None:
    await _reader(client, session)

    response = await client.put("/v1/reader/prefs", json={**DEFAULTS, **payload})

    assert response.status_code == 422


async def test_saving_prefs_requires_a_session(client: httpx.AsyncClient) -> None:
    assert (await client.get("/v1/reader/prefs")).status_code == 401
    assert (await client.put("/v1/reader/prefs", json=DEFAULTS)).status_code == 401
