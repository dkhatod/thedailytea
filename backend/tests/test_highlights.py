"""Marks in the margin (docs/reader-rebuild-design.md (Stories and annotations), ADR-0014).

**Written before the implementation** (TDD). Marked `slow`: real Postgres.

Contract under test:

- A highlight is a body block index plus a character range inside that block,
  never a document offset, so a split story cannot shift it (ADR-0013 §11).
- It carries the quoted text, so a reader never loses a mark to a re-render.
- Scoping: another reader's highlight is invisible in a list and 404 on edit or
  delete. It never says "exists but forbidden".
- The range is validated: an empty or inverted range, a negative block index and
  an unknown colour are all rejected at the edge.
- `item_highlights` pins what it points at: it is in the retention registry, so
  a marked version is never pruned.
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
from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"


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
    await _sweep(session)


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


async def _version(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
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


async def _version_with_body(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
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


async def _printed_edition(
    session: AsyncSession, user_id: uuid.UUID, version_id: uuid.UUID, *, printed: bool
) -> uuid.UUID:
    """An edition row; with printed=True it actually includes the version."""
    profile_id = await seed_profile(session, user_id=user_id)
    edition_id = uuid.uuid4()
    now = datetime.now(UTC)
    await session.execute(
        text(
            "INSERT INTO editions (id, profile_id, number, local_date, composed_at, trigger,"
            " status, frozen_layout, frozen_sources, composer_version, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', 'ready', '{}'::jsonb, '{}'::jsonb,"
            " 'curated/1', :u)"
        ),
        {"e": edition_id, "p": profile_id, "d": now.date(), "now": now, "u": user_id},
    )
    if printed:
        await session.execute(
            text(
                "INSERT INTO edition_items (edition_id, user_id, section_key, position,"
                " item_version_id, display, reasons)"
                " VALUES (:e, :u, 'read', 0, :v, '{}'::jsonb,"
                " '[{\"kind\":\"limit\",\"code\":\"printed\",\"params\":{}}]'::jsonb)"
            ),
            {"e": edition_id, "u": user_id, "v": version_id},
        )
    await session.commit()
    return edition_id


def _mark(version_id: uuid.UUID, **over: object) -> dict[str, object]:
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


async def test_a_highlight_is_stored_and_listed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)

    created = await client.post("/v1/highlights", json=_mark(version_id))
    assert created.status_code == 201
    body = created.json()
    assert body["block_index"] == 2
    assert body["start_offset"] == 4
    assert body["end_offset"] == 18
    assert body["quote"] == "the sentence that mattered"

    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert listed.status_code == 200
    assert [h["id"] for h in listed.json()["items"]] == [body["id"]]


async def test_a_note_can_be_added_and_the_mark_deleted(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)
    mark = (await client.post("/v1/highlights", json=_mark(version_id))).json()

    patched = await client.patch(f"/v1/highlights/{mark['id']}", json={"note": "ask about this"})
    assert patched.status_code == 200
    assert patched.json()["note"] == "ask about this"

    assert (await client.delete(f"/v1/highlights/{mark['id']}")).status_code == 204
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert listed.json()["items"] == []


async def test_another_reader_sees_nothing_and_cannot_touch_it(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await _reader(client, session)
    version_id = await _version(session, first)
    mark = (await client.post("/v1/highlights", json=_mark(version_id))).json()

    client.cookies.clear()
    await _reader(client, session)

    # An owned mark cannot be created against another reader's private version.
    refused = await client.post("/v1/highlights", json=_mark(version_id))
    assert refused.status_code == 404
    assert (await client.get(f"/v1/items/{version_id}/highlights")).status_code == 404
    patched = await client.patch(f"/v1/highlights/{mark['id']}", json={"note": "x"})
    assert patched.status_code == 404
    assert (await client.delete(f"/v1/highlights/{mark['id']}")).status_code == 404


async def test_a_missing_version_cannot_be_marked_or_listed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await _reader(client, session)
    version_id = uuid.uuid4()
    assert (await client.get(f"/v1/items/{version_id}/highlights")).status_code == 404
    assert (await client.post("/v1/highlights", json=_mark(version_id))).status_code == 404


@pytest.mark.parametrize(
    "over",
    [
        {"start_offset": 10, "end_offset": 10},
        {"start_offset": 20, "end_offset": 5},
        {"block_index": -1},
        {"colour": "chartreuse"},
    ],
)
async def test_a_range_or_colour_the_reader_cannot_draw_is_rejected(
    client: httpx.AsyncClient, session: AsyncSession, over: dict[str, object]
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)

    assert (await client.post("/v1/highlights", json=_mark(version_id, **over))).status_code == 422


async def test_the_same_range_twice_is_still_one_mark(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)

    first = await client.post("/v1/highlights", json=_mark(version_id))
    second = await client.post("/v1/highlights", json=_mark(version_id))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert len(listed.json()["items"]) == 1


@pytest.mark.parametrize("blank", ["", "   ", "\n\t "])
async def test_a_comment_cannot_be_empty(
    client: httpx.AsyncClient, session: AsyncSession, blank: str
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)

    refused = await client.post("/v1/highlights", json=_mark(version_id, note=blank))
    assert refused.status_code == 422

    mark = (await client.post("/v1/highlights", json=_mark(version_id))).json()
    refused_edit = await client.patch(f"/v1/highlights/{mark['id']}", json={"note": blank})
    assert refused_edit.status_code == 422
    # The mark and its silence survive a refused edit.
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert listed.json()["items"][0]["note"] is None


async def test_a_comment_is_stored_trimmed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)

    created = await client.post("/v1/highlights", json=_mark(version_id, note="  ask about this  "))

    assert created.status_code == 201
    assert created.json()["note"] == "ask about this"


async def test_a_second_comment_on_the_same_range_joins_the_first(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version(session, user_id)

    first = await client.post("/v1/highlights", json=_mark(version_id, note="First thought."))
    second = await client.post("/v1/highlights", json=_mark(version_id, note="Second thought."))
    repeat = await client.post("/v1/highlights", json=_mark(version_id, note="Second thought."))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["note"] == "First thought.\n\nSecond thought."
    # The same words again are not appended twice.
    assert repeat.json()["note"] == "First thought.\n\nSecond thought."
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert len(listed.json()["items"]) == 1


async def test_highlights_require_a_session(client: httpx.AsyncClient) -> None:
    version_id = uuid.uuid4()
    assert (await client.get(f"/v1/items/{version_id}/highlights")).status_code == 401
    assert (await client.post("/v1/highlights", json=_mark(version_id))).status_code == 401


def test_a_marked_version_is_never_pruned() -> None:
    assert "item_highlights" in RETENTION_REGISTRY


async def test_a_quote_that_is_not_the_marked_slice_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice E3: capture verifies the selected bytes against the version."""
    user_id = await _reader(client, session)
    version_id = await _version_with_body(session, user_id)
    ok = await client.post("/v1/highlights", json=_mark(version_id, quote="sentence that "))
    assert ok.status_code == 201, ok.text
    bad = await client.post("/v1/highlights", json=_mark(version_id, quote="different words"))
    assert bad.status_code == 422
    assert "highlight_range" in bad.text


async def test_a_range_outside_the_block_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    version_id = await _version_with_body(session, user_id)
    outside = await client.post(
        "/v1/highlights",
        json=_mark(version_id, start_offset=4, end_offset=999, quote="sentence that "),
    )
    assert outside.status_code == 422
    assert "highlight_range" in outside.text
    no_block = await client.post(
        "/v1/highlights", json=_mark(version_id, block_index=9, quote="sentence that ")
    )
    assert no_block.status_code == 422


async def test_origin_edition_must_have_printed_the_version(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice E2: origin is verified against actual inclusion, snapshotted
    at capture, and unattributed stays unattributed."""
    user_id = await _reader(client, session)
    version_id = await _version_with_body(session, user_id)
    edition_id = await _printed_edition(session, user_id, version_id, printed=True)
    other_id = await _printed_edition(session, user_id, version_id, printed=False)

    created = await client.post(
        "/v1/highlights",
        json=_mark(version_id, quote="sentence that ", edition_id=str(edition_id)),
    )
    assert created.status_code == 201, created.text
    row = await session.execute(
        text(
            "SELECT origin_edition_id, origin_title, origin_source_name FROM item_highlights"
            " WHERE user_id = :u AND item_version_id = :v"
        ),
        {"u": user_id, "v": version_id},
    )
    stored = row.mappings().one()
    assert str(stored["origin_edition_id"]) == str(edition_id)
    assert stored["origin_title"] == "A story worth marking"
    assert stored["origin_source_name"] == "alpha"

    wrong = await client.post(
        "/v1/highlights",
        json=_mark(
            version_id,
            block_index=0,
            start_offset=0,
            end_offset=5,
            quote="Alpha",
            edition_id=str(other_id),
        ),
    )
    assert wrong.status_code == 422
    assert "highlight_origin" in wrong.text

    plain = await client.post(
        "/v1/highlights",
        json=_mark(version_id, block_index=0, start_offset=0, end_offset=5, quote="Alpha"),
    )
    assert plain.status_code == 201, plain.text
    row = await session.execute(
        text(
            "SELECT origin_edition_id FROM item_highlights"
            " WHERE user_id = :u AND item_version_id = :v AND block_index = 0"
        ),
        {"u": user_id, "v": version_id},
    )
    assert row.scalar_one() is None


async def test_offsets_count_utf16_units_not_code_points(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice E3 + §9.1: an astral character is two offset units (JS string
    length), so 'bcdef' after an emoji is units [2:7], not code points."""
    user_id = await _reader(client, session)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    _item_id, version_id = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"hu{uuid.uuid4().hex[:8]}",
        title="Emoji lead",
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=datetime.now(UTC) - timedelta(hours=1),
        payload={"body": [{"kind": "paragraph", "text": "\U0001f600bcdefghij"}]},
    )
    await session.commit()
    created = await client.post(
        "/v1/highlights",
        json=_mark(version_id, block_index=0, start_offset=2, end_offset=7, quote="bcdef"),
    )
    assert created.status_code == 201, created.text
