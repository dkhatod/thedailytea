"""Compressed plan, wire and item payload storage against Postgres."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

import brotli
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage_codec import canonical_json, unpack_json
from app.repositories.item_payload import payload_object
from app.repositories.item_search import ItemSearchRepository
from app.repositories.item_version_read import ItemVersionRead
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.picture_scope_repo import PictureScopeRepo
from app.repositories.plan_wire import EditionPlanWireRepo
from app.repositories.pool import PoolRepository
from app.repositories.pool_load import load_pool
from app.services import reader_plan
from tests.compose_fixtures import link_source, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


async def _edition(session: AsyncSession, *, user_id: uuid.UUID) -> uuid.UUID:
    profile_id = await seed_profile(session, user_id=user_id)
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb, '{}'::jsonb,"
            " 'curated/13', 13, 'page-plan/13', '{}'::jsonb, 1, :u)"
        ),
        {"e": edition_id, "p": profile_id, "d": NOW.date(), "now": NOW, "u": user_id},
    )
    return edition_id


async def test_page_plan_and_wire_rows_are_brotli_and_read_back_exactly(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    edition_id = await _edition(session, user_id=user)
    plan = json.loads((ROOT / "frontend/src/lib/curated/fixtures/lead.json").read_text())
    await EditionPagePlanRepo(session, user_id=user).add(edition_id=edition_id, plans={"a4": plan})
    packed_plan = await session.scalar(
        text(
            "SELECT page_plan FROM edition_page_plans"
            " WHERE user_id = :u AND edition_id = :e AND frame_id = 'a4'"
        ),
        {"u": user, "e": edition_id},
    )
    raw_plan = canonical_json(plan)
    assert isinstance(packed_plan, (bytes, bytearray, memoryview))
    assert unpack_json(bytes(packed_plan)) == plan
    assert len(bytes(packed_plan)) < len(raw_plan)
    assert brotli.decompress(bytes(packed_plan)) == raw_plan
    assert (
        await EditionPagePlanRepo(session, user_id=user).read(edition_id=edition_id, frame_id="a4")
        == plan
    )

    artifact = reader_plan.wire_artifacts(plan)[0]
    await EditionPlanWireRepo(session, user_id=user).add_wire(
        edition_id=edition_id,
        artifacts=[{"frame_id": "a4", "page_n": 0, "body": artifact.body, "etag": artifact.etag}],
    )
    stored = await session.scalar(
        text(
            "SELECT body FROM edition_plan_wire"
            " WHERE user_id = :u AND edition_id = :e AND frame_id = 'a4' AND page_n = 0"
        ),
        {"u": user, "e": edition_id},
    )
    assert bytes(stored) == artifact.body
    assert brotli.decompress(bytes(stored)) == reader_plan.wire_body(plan, None)
    assert len(artifact.body) < len(reader_plan.wire_body(plan, None))


async def test_item_payload_is_brotli_at_rest_and_every_reader_decodes_it(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    profile_id = await seed_profile(session, user_id=user)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    await link_source(
        session, user_id=user, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    pool = PoolRepository(session, user_id=user)
    item_id = await pool.item_id(source_id, "harbour")
    payload = {
        "title": "Harbour",
        "summary": "Cobalt brief",
        "open_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": "The harbour board met on Tuesday. " * 120},
            {"kind": "list", "items": ["literal 100%_match", {"text": "objectneedle"}]},
            {"kind": "image", "url": "https://example.test/secretneedle.jpg"},
        ],
        "hiddenneedle": "unused",
    }
    version_id = await pool.insert_version(
        item_id=item_id,
        type="article",
        schema_version=1,
        title="Harbour",
        url="https://example.test/story",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload=payload,
        content_hash=uuid.uuid4().bytes * 2,
        content_hash_version=6,
        fetched_at=NOW,
    )
    row = (
        await session.execute(
            text(
                "SELECT payload, payload_brotli FROM item_versions WHERE user_id = :u AND id = :v"
            ),
            {"u": user, "v": version_id},
        )
    ).one()
    assert row[0] == {}
    assert row[1] is not None
    assert payload_object(row[0], row[1]) == payload
    raw = json.dumps(
        payload, default=str, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    assert len(bytes(row[1])) < len(raw)

    read = await ItemVersionRead(session, user_id=user).get(version_id)
    assert read.payload == payload
    scope = PictureScopeRepo(session, user_id=user)
    assert await scope.holds(item_id=item_id, url="https://example.test/secretneedle.jpg")
    assert not await scope.holds(item_id=item_id, url="https://example.test/absent.jpg")
    assert await scope.payloads(item_id=item_id) == [payload]

    loaded = await load_pool(
        session,
        profile_id=profile_id,
        user_id=user,
        source_ids=[source_id],
        now=NOW,
    )
    assert [candidate.payload for candidate in loaded.candidates] == [payload]
    search = ItemSearchRepository(session, user_id=user)
    for query in (["harbour"], ["cobalt"], ["100%_match"]):
        found = await search.search(terms=query, limit=5, cursor=None, seen_only=False)
        assert [row["item_id"] for row in found] == [item_id]
        assert set(found[0]) == {
            "item_id",
            "item_version_id",
            "source_id",
            "source_name",
            "type",
            "title",
            "url",
            "published_at",
            "fetched_at",
            "created_at",
        }
    for query in (["objectneedle"], ["secretneedle"], ["hiddenneedle"], ["absentword"]):
        assert await search.search(terms=query, limit=5, cursor=None, seen_only=False) == []
