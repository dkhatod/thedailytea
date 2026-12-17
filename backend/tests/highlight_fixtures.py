"""What both highlight suites share: the app, a reader, and a version to mark.

Real Postgres, real routes, real sessions. Routes commit, so `client` sweeps the
users a test created once the test ends. The tests live in `test_highlights.py`
(the mark as a record: store, list, note, delete, scope) and
`test_highlight_capture_api.py` (a selection the version's bytes must justify).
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
from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.fixtures_app import app_client
from tests.support import make_user

COOKIE = "tdt_session"
_CREATED: list[uuid.UUID] = []

# Removed in dependency order: `sources.user_id` has no cascade, so deleting the
# user first violates it, and a failed delete leaves the session aborted — which
# is exactly how rows leak into the next run. Every id is a parameter.
_SWEEP = (
    "DELETE FROM item_highlights WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_items WHERE user_id = ANY(:ids)",
    "DELETE FROM editions WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


async def _sweep(session: AsyncSession) -> None:
    await session.rollback()
    if _CREATED:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": _CREATED})
        _CREATED.clear()
    await session.commit()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database) as c:
        yield c
    await _sweep(session)


async def reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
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


async def make_version(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    """An item version to mark, seeded through the same helpers editions use."""
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    _item_id, version_id = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"h{uuid.uuid4().hex[:8]}",
        title="A story worth marking",
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=datetime.now(UTC) - timedelta(hours=1),
    )
    await session.commit()
    return version_id


async def make_version_with_body(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    """A version whose body block 2 is known text: slice [4:18] is 'sentence that '."""
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    _item_id, version_id = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"hb{uuid.uuid4().hex[:8]}",
        title="A story worth marking",
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=datetime.now(UTC) - timedelta(hours=1),
        payload={
            "body": [
                {"kind": "paragraph", "text": "Alpha lead paragraph."},
                {"kind": "paragraph", "text": "Beta middle paragraph."},
                {"kind": "paragraph", "text": "the sentence that mattered here"},
            ]
        },
    )
    await session.commit()
    return version_id


async def make_printed_edition(
    session: AsyncSession, user_id: uuid.UUID, version_id: uuid.UUID, *, printed: bool
) -> uuid.UUID:
    """An edition row; with printed=True it actually includes the version."""
    from app.curated.contracts.common import SCHEMA_VERSION

    profile_id = await seed_profile(session, user_id=user_id)
    edition_id = uuid.uuid4()
    now = datetime.now(UTC)
    await session.execute(
        text(
            "INSERT INTO editions (id, profile_id, number, local_date, composed_at, trigger,"
            " status, frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', 'ready', '{}'::jsonb, '{}'::jsonb,"
            " :v, :u)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "d": now.date(),
            "now": now,
            "u": user_id,
            "v": f"curated/{SCHEMA_VERSION}",
        },
    )
    if printed:
        await session.execute(
            text(
                "INSERT INTO edition_items (edition_id, user_id, section_key, position,"
                " item_version_id, display, reasons)"
                " VALUES (:e, :u, 'read', 0, :v, '{}'::jsonb,"
                ' \'[{"kind":"limit","code":"printed","params":{}}]\'::jsonb)'
            ),
            {"e": edition_id, "u": user_id, "v": version_id},
        )
    await session.commit()
    return edition_id


def mark_payload(version_id: uuid.UUID, **over: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "item_version_id": str(version_id),
        "block_index": 2,
        "start_offset": 4,
        "end_offset": 18,
        "quote": "the sentence that mattered",
        "colour": "amber",
    }
    payload.update(over)
    return payload
