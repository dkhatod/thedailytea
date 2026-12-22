"""Marks in the margin: the mark as a record (ADR-0014).

**Written before the implementation** (TDD). Marked `slow`: real Postgres.

This module owns what a stored mark *is* and who may touch it:

- A highlight is a body block index plus a character range inside that block,
  never a document offset, so a split story cannot shift it (ADR-0013 §11).
- It carries the quoted text, so a reader never loses a mark to a re-render.
- Scoping: another reader's highlight is invisible in a list and 404 on edit or
  delete. It never says "exists but forbidden".
- The same range twice is one mark, and a second comment joins the first.
- `item_highlights` pins what it points at: it is in the retention registry, so
  a marked version is never pruned.

Whether a selection is *true of the version* — a range the reader can draw, the
quoted slice, the origin edition, UTF-16 offsets — is
`test_highlight_capture_api.py`.
"""

from __future__ import annotations

import uuid

import httpx2 as httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.retention import RETENTION_REGISTRY
from tests.highlight_fixtures import client as client
from tests.highlight_fixtures import make_version, mark_payload, reader

pytestmark = pytest.mark.slow


async def test_a_highlight_is_stored_and_listed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)

    created = await client.post("/v1/highlights", json=mark_payload(version_id))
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
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)
    mark = (await client.post("/v1/highlights", json=mark_payload(version_id))).json()

    patched = await client.patch(f"/v1/highlights/{mark['id']}", json={"note": "ask about this"})
    assert patched.status_code == 200
    assert patched.json()["note"] == "ask about this"

    assert (await client.delete(f"/v1/highlights/{mark['id']}")).status_code == 204
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert listed.json()["items"] == []


async def test_another_reader_sees_nothing_and_cannot_touch_it(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await reader(client, session)
    version_id = await make_version(session, first)
    mark = (await client.post("/v1/highlights", json=mark_payload(version_id))).json()

    client.cookies.clear()
    await reader(client, session)

    # An owned mark cannot be created against another reader's private version.
    refused = await client.post("/v1/highlights", json=mark_payload(version_id))
    assert refused.status_code == 404
    assert (await client.get(f"/v1/items/{version_id}/highlights")).status_code == 404
    patched = await client.patch(f"/v1/highlights/{mark['id']}", json={"note": "x"})
    assert patched.status_code == 404
    assert (await client.delete(f"/v1/highlights/{mark['id']}")).status_code == 404


async def test_a_missing_version_cannot_be_marked_or_listed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    await reader(client, session)
    version_id = uuid.uuid4()
    assert (await client.get(f"/v1/items/{version_id}/highlights")).status_code == 404
    assert (await client.post("/v1/highlights", json=mark_payload(version_id))).status_code == 404


async def test_the_same_range_twice_is_still_one_mark(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)

    first = await client.post("/v1/highlights", json=mark_payload(version_id))
    second = await client.post("/v1/highlights", json=mark_payload(version_id))

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert len(listed.json()["items"]) == 1


@pytest.mark.parametrize("blank", ["", "   ", "\n\t "])
async def test_a_comment_cannot_be_empty(
    client: httpx.AsyncClient, session: AsyncSession, blank: str
) -> None:
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)

    refused = await client.post("/v1/highlights", json=mark_payload(version_id, note=blank))
    assert refused.status_code == 422

    mark = (await client.post("/v1/highlights", json=mark_payload(version_id))).json()
    refused_edit = await client.patch(f"/v1/highlights/{mark['id']}", json={"note": blank})
    assert refused_edit.status_code == 422
    # The mark and its silence survive a refused edit.
    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert listed.json()["items"][0]["note"] is None


async def test_a_comment_is_stored_trimmed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)

    created = await client.post(
        "/v1/highlights", json=mark_payload(version_id, note="  ask about this  ")
    )

    assert created.status_code == 201
    assert created.json()["note"] == "ask about this"


async def test_a_second_comment_on_the_same_range_joins_the_first(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await reader(client, session)
    version_id = await make_version(session, user_id)

    first = await client.post(
        "/v1/highlights", json=mark_payload(version_id, note="First thought.")
    )
    second = await client.post(
        "/v1/highlights", json=mark_payload(version_id, note="Second thought.")
    )
    repeat = await client.post(
        "/v1/highlights", json=mark_payload(version_id, note="Second thought.")
    )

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
    assert (await client.post("/v1/highlights", json=mark_payload(version_id))).status_code == 401


def test_a_marked_version_is_never_pruned() -> None:
    assert "item_highlights" in RETENTION_REGISTRY
