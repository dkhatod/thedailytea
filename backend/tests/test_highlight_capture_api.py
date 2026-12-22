"""A captured selection has to be true of the version it points at (ADR-0013 §11).

POST /v1/highlights. At the edge: an empty or inverted range, a negative block
index and a colour the reader cannot draw are all refused. Against the material
itself: the quote must be the marked slice, the range must sit inside its block,
an origin edition must actually have printed the version, and offsets count
UTF-16 units rather than code points.

The mark as a record — store, list, note, delete, scope, retention — is
`test_highlights.py`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import seed_item, seed_source
from tests.highlight_fixtures import client as client
from tests.highlight_fixtures import (
    make_printed_edition,
    make_version,
    make_version_with_body,
    mark_payload,
    reader,
)

pytestmark = pytest.mark.slow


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
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)

    assert (
        await client.post("/v1/highlights", json=mark_payload(version_id, **over))
    ).status_code == 422


async def test_a_quote_that_is_not_the_marked_slice_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice E3: capture verifies the selected bytes against the version."""
    user_id = await reader(client, session)
    version_id = await make_version_with_body(session, user_id)
    ok = await client.post("/v1/highlights", json=mark_payload(version_id, quote="sentence that "))
    assert ok.status_code == 201, ok.text
    bad = await client.post(
        "/v1/highlights", json=mark_payload(version_id, quote="different words")
    )
    assert bad.status_code == 422
    assert "highlight_range" in bad.text


async def test_a_range_outside_the_block_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    version_id = await make_version_with_body(session, user_id)
    outside = await client.post(
        "/v1/highlights",
        json=mark_payload(version_id, start_offset=4, end_offset=999, quote="sentence that "),
    )
    assert outside.status_code == 422
    assert "highlight_range" in outside.text
    no_block = await client.post(
        "/v1/highlights", json=mark_payload(version_id, block_index=9, quote="sentence that ")
    )
    assert no_block.status_code == 422


async def test_origin_edition_must_have_printed_the_version(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice E2: origin is verified against actual inclusion, snapshotted
    at capture, and unattributed stays unattributed."""
    user_id = await reader(client, session)
    version_id = await make_version_with_body(session, user_id)
    edition_id = await make_printed_edition(session, user_id, version_id, printed=True)
    other_id = await make_printed_edition(session, user_id, version_id, printed=False)

    created = await client.post(
        "/v1/highlights",
        json=mark_payload(version_id, quote="sentence that ", edition_id=str(edition_id)),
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
        json=mark_payload(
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
        json=mark_payload(version_id, block_index=0, start_offset=0, end_offset=5, quote="Alpha"),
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
    user_id = await reader(client, session)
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
        json=mark_payload(version_id, block_index=0, start_offset=2, end_offset=7, quote="bcdef"),
    )
    assert created.status_code == 201, created.text
