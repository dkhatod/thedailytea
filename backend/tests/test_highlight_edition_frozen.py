from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from tests.edition_manifest_fixtures import publish_edition
from tests.support import make_user

pytestmark = pytest.mark.slow
COOKIE = "tdt_session"


async def authenticate(
    client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID
) -> None:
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


async def frozen_snapshot(
    client: httpx.AsyncClient, edition_id: uuid.UUID
) -> list[tuple[str, object]]:
    rows: list[tuple[str, object]] = []
    for frame in ("a4", "phone"):
        plan = await client.get(
            f"/v1/editions/{edition_id}/plan",
            params={"frame": frame},
            headers={"accept-encoding": "identity"},
        )
        assert plan.status_code == 200, plan.text
        rows.append((f"plan:{frame}", (plan.content, plan.headers["etag"])))
        wire = await client.get(
            f"/v1/editions/{edition_id}/plan/wire",
            params={"frame": frame, "encoding": "gzip"},
            headers={"accept-encoding": "identity"},
        )
        assert wire.status_code == 200, wire.text
        rows.append((f"wire:{frame}", (wire.content, wire.headers["etag"])))
    return rows


async def mark_target(
    session: AsyncSession, user_id: uuid.UUID, edition_id: uuid.UUID
) -> tuple[uuid.UUID, int, int, str]:
    row = await session.execute(
        text(
            "SELECT ei.item_version_id, v.payload->'body'->0->>'text' AS body"
            " FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
            " WHERE ei.edition_id = :e AND ei.user_id = :u"
            " ORDER BY ei.position LIMIT 1"
        ),
        {"e": edition_id, "u": user_id},
    )
    record = row.mappings().one()
    body = record["body"]
    start = body.index("harbour board")
    return record["item_version_id"], 0, start, "harbour board"


async def test_mark_create_and_delete_leave_frozen_plans_bytes_etags_and_other_paper_unchanged(
    client: httpx.AsyncClient, session: AsyncSession, caplog: pytest.LogCaptureFixture
) -> None:
    user = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=user)
    other_id, _ = await publish_edition(session, user_id=user)
    version_id, block_index, start, quote = await mark_target(session, user, edition_id)
    await authenticate(client, session, user)
    before = await frozen_snapshot(client, edition_id)
    other_before = await frozen_snapshot(client, other_id)

    note = "PRIVATE-NOTE-SENTINEL-7341"
    caplog.set_level(logging.DEBUG)
    created = await client.post(
        "/v1/highlights",
        json={
            "item_version_id": str(version_id),
            "block_index": block_index,
            "start_offset": start,
            "end_offset": start + len(quote),
            "quote": quote,
            "colour": "amber",
            "note": note,
            "edition_id": str(edition_id),
        },
    )
    assert created.status_code == 201, created.text
    mark = created.json()
    assert await frozen_snapshot(client, edition_id) == before
    assert await frozen_snapshot(client, other_id) == other_before

    listed = await client.get(f"/v1/items/{version_id}/highlights")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()["items"]] == [mark["id"]]

    deleted = await client.delete(f"/v1/highlights/{mark['id']}?id={mark['id']}")
    assert deleted.status_code == 204, deleted.text
    assert await frozen_snapshot(client, edition_id) == before
    assert await frozen_snapshot(client, other_id) == other_before
    assert note not in caplog.text
    assert quote not in caplog.text


async def test_foreign_reader_gets_404_on_the_edition_plan_and_mark(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    version_id, block_index, start, quote = await mark_target(session, owner, edition_id)
    await authenticate(client, session, owner)
    created = await client.post(
        "/v1/highlights",
        json={
            "item_version_id": str(version_id),
            "block_index": block_index,
            "start_offset": start,
            "end_offset": start + len(quote),
            "quote": quote,
            "colour": "amber",
            "edition_id": str(edition_id),
        },
    )
    assert created.status_code == 201, created.text
    mark_id = created.json()["id"]

    stranger = await make_user(session)
    await authenticate(client, session, stranger)
    plan = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    assert plan.status_code == 404
    wire = await client.get(f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4"})
    assert wire.status_code == 404
    assert (await client.get(f"/v1/items/{version_id}/highlights")).status_code == 404
    assert (await client.patch(f"/v1/highlights/{mark_id}", json={"note": "x"})).status_code == 404
    assert (await client.delete(f"/v1/highlights/{mark_id}?id={mark_id}")).status_code == 404
