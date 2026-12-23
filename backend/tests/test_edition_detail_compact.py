"""The edition detail returns live owed pictures without reading full plans."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.auth import tokens
from app.repositories.edition_detail import EditionDetailReadRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.services.composer_record import CURRENT_VERSION, plan_index_rows
from app.services.picture_facts_store import PictureFactsStore
from app.services.picture_page_need import printed_owed
from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.manifest_rows import manifest_json
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
A = "https://img.test/a.jpg"
B = "https://img.test/b.jpg"
C = "https://img.test/c.jpg"
D = "https://img.test/d.jpg"
D2 = "https://img.test/d2.jpg"
E = "https://img.test/e.jpg"
F = "https://img.test/f.jpg"
G = "https://img.test/g.jpg"
H = "https://img.test/h.jpg"
I_URL = "https://img.test/i.jpg"
PRIM = "https://img.test/prim-missing.jpg"


def edge_plans() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    composer: dict[str, Any] = {
        "editorial": {
            "features": [
                {
                    "cut": {
                        "blocks": [
                            {"kind": "picture", "picture": {"url": A, "missing": True}},
                            {"kind": "picture", "picture": {"url": A}},
                            {
                                "kind": "picture",
                                "picture": {
                                    "url": B,
                                    "missing": True,
                                    "unmeasured_reason": "absent",
                                },
                            },
                            {"kind": "picture", "picture": {"url": B, "missing": "true"}},
                            {
                                "kind": "picture",
                                "picture": {"url": C, "unmeasured_reason": "absent"},
                            },
                            {"kind": "picture", "picture": {"url": "   "}},
                            {"kind": "picture", "picture": {"url": 42}},
                            {
                                "kind": "picture",
                                "picture": {"url": " " + F + " ", "missing": False},
                            },
                            {
                                "kind": "picture",
                                "picture": {"url": E, "inner": {"picture": {"url": G}}},
                            },
                            {"picture": {"url": A}, "type": "picture", "src": H},
                            {"kind": "picture", "picture": None},
                            {"kind": "text", "blocks": [[{"deep": {"picture": {"url": I_URL}}}]]},
                        ]
                    }
                }
            ]
        },
        "critic": {},
        "left_out": [],
        "pages": [
            {"index": {"rows": True}},
            {"index": {"rows": 1.0}},
            {"index": {"rows": "9"}},
            {"index": {"rows": 12}},
            {"index": {"rows": 99}},
        ],
    }
    a4: dict[str, Any] = {
        "schema_version": "1",
        "pages": [
            {
                "n": 1,
                "primitives": [
                    {"type": "picture", "src": PRIM, "missing": True},
                    {"type": "picture", "src": B},
                    {"type": "picture", "src": ""},
                    {"type": "picture", "src": 7},
                    {"type": "picture", "src": H, "missing": True},
                    {"type": "picture", "src": C, "unmeasured_reason": "absent"},
                    {"type": "picture", "src": A, "picture": {"url": B}},
                ],
            }
        ],
    }
    phone: dict[str, Any] = {"schema_version": "1", "pages": [{"n": 1, "primitives": []}]}
    return composer, a4, phone


async def seed_edition(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
    number: int,
    composer: dict[str, Any],
    frames: dict[str, dict[str, Any]],
    images: list[Any],
) -> uuid.UUID:
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count, user_id)"
            " VALUES (:e, :p, :n, :d, :now, 'manual',"
            " CAST(:layout AS jsonb), CAST(:sources AS jsonb), CAST(:plan AS jsonb), :version,"
            " 13, 'page-plan/13', CAST(:m AS jsonb), 1, :u)"
        ),
        {
            "e": edition_id,
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=profile_id,
                number=number,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version=CURRENT_VERSION,
                plan_schema_version=13,
                renderer_version="page-plan/13",
            ),
            "p": profile_id,
            "n": number,
            "d": NOW.date(),
            "now": NOW,
            "layout": json.dumps(
                {"sections": [{"key": "lead", "title": "Lead"}, {"key": "quiet", "title": "Quiet"}]}
            ),
            "sources": json.dumps({"alpha": {"name": "Alpha", "source_id": str(source_id)}}),
            "version": CURRENT_VERSION,
            "plan": json.dumps(composer),
            "u": user_id,
        },
    )
    await EditionPagePlanRepo(session, user_id=user_id).add(edition_id=edition_id, plans=frames)
    rows = []
    for index, image in enumerate(images):
        _, version_id = await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"edge-{number}-{index}",
            title=f"Edge story {index}",
            url=f"https://example.test/edge-{number}-{index}",
            published_at=NOW,
            payload={"title": f"Edge story {index}", "summary": "summary", "image": image},
        )
        rows.append(
            {
                "edition_id": edition_id,
                "rundown_group": "lead" if index == 0 else "more",
                "position": index,
                "item_version_id": version_id,
                "reasons": [{"kind": "pool", "code": "matched_feed", "params": {"alias": "alpha"}}],
                "user_id": user_id,
            }
        )
    if rows:
        from app.repositories.edition_writes import EditionWriteRepo

        await EditionWriteRepo(session).add_items(rows)
    return edition_id


async def auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set("tdt_session", raw)


async def test_detail_owed_semantics_and_compact_queries(
    client: httpx.AsyncClient,
    session: AsyncSession,
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="alpha")
    composer, a4, phone = edge_plans()
    images: list[Any] = [
        {"url": D, "nested": {"picture": {"url": D2}}},
        "not-a-picture",
        {"url": E},
    ]
    edition_id = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        source_id=source,
        number=1,
        composer=composer,
        frames={"a4": a4, "phone": phone},
        images=images,
    )
    await session.execute(
        text("INSERT INTO read_clearings (user_id, scope_key, generation) VALUES (:u, 'user', 4)"),
        {"u": user},
    )
    await session.execute(
        text("INSERT INTO read_clearings (user_id, scope_key, generation) VALUES (:u, :k, 9)"),
        {"u": user, "k": f"paper:{profile}"},
    )
    await session.commit()
    await auth(client, session, user)

    expected = printed_owed(composer, a4, phone)
    assert expected == 9
    assert printed_owed(composer, a4, phone, {"picture": images[0]}, {"picture": images[2]}) == 11
    transport = cast("Any", client._transport)
    sync_engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    statements: list[str] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        lowered = statement.lower()
        if any(
            table in lowered
            for table in ("editions", "edition_items", "edition_page_plans", "read_clearings")
        ):
            statements.append(statement)

    event.listen(sync_engine, "before_cursor_execute", capture)
    try:
        first = await client.get(f"/v1/editions/{edition_id}")
    finally:
        event.remove(sync_engine, "before_cursor_execute", capture)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["owed_pictures"] == expected
    assert body["plan_index_rows"] == plan_index_rows(composer) == 12
    assert body["read_generation"] == 4
    assert body["paper_generation"] == 9
    assert len(statements) == 3, [s[:80] for s in statements]

    store = PictureFactsStore.at()
    store.write(A, {"capacity": {"px_w": 10, "px_h": 10}})
    stale = store.path(F)
    stale.write_text(
        json.dumps(
            {
                "address": F,
                "facts": {},
                "facts_version": "0",
                "content_digest": None,
                "measured_at": 0.0,
            }
        )
    )
    second = await client.get(f"/v1/editions/{edition_id}")
    assert second.json()["owed_pictures"] == expected - 1, (
        "A is measured; stale facts for F leave it owed"
    )


async def test_detail_plan_index_rows_defaults_when_none_valid_and_clearings_default_zero(
    client: httpx.AsyncClient,
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="alpha")
    empty: dict[str, Any] = {"schema_version": "1", "pages": []}
    composers = [
        {
            "editorial": {},
            "pages": [
                {"index": {"rows": True}},
                {"index": {"rows": 2.5}},
                {"index": {"rows": "7"}},
            ],
        },
        {"editorial": {}, "pages": {"not": "a list"}},
    ]
    editions = []
    for offset, composer in enumerate(composers):
        editions.append(
            await seed_edition(
                session,
                user_id=user,
                profile_id=profile,
                source_id=source,
                number=2 + offset,
                composer=composer,
                frames={"a4": empty},
                images=[],
            )
        )
    await session.commit()
    await auth(client, session, user)
    for edition_id in editions:
        response = await client.get(f"/v1/editions/{edition_id}")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["plan_index_rows"] is None
        assert body["owed_pictures"] == 0
        assert body["read_generation"] == 0
        assert body["paper_generation"] == 0
        assert body["quiet_sections"] == [
            {"section_key": "lead", "title": "Lead", "empty": "Nothing new today."},
            {"section_key": "quiet", "title": "Quiet", "empty": "Nothing new today."},
        ]


async def test_detail_compact_reads_stay_constant_as_plan_filler_grows(
    client: httpx.AsyncClient,
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="alpha")
    small_composer = {"editorial": {"blocks": [{"picture": {"url": A}}, {"text": "x" * 10}]}}
    big_composer = {
        "editorial": {"blocks": [{"picture": {"url": A}}, {"text": "x" * 100000}]},
        "left_out": [{"blob": "y" * 300000}],
    }
    small_a4 = {
        "schema_version": "1",
        "pages": [
            {
                "n": 1,
                "primitives": [{"type": "picture", "src": A}, {"type": "text", "text": "z" * 10}],
            }
        ],
    }
    big_a4 = {
        "schema_version": "1",
        "pages": [
            {
                "n": 1,
                "primitives": [
                    {"type": "picture", "src": A},
                    {"type": "text", "text": "z" * 600000},
                ],
            }
        ],
    }
    small_id = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        source_id=source,
        number=10,
        composer=small_composer,
        frames={"a4": small_a4},
        images=[],
    )
    big_id = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        source_id=source,
        number=11,
        composer=big_composer,
        frames={"a4": big_a4},
        images=[],
    )
    await session.commit()
    await auth(client, session, user)
    repo = EditionDetailReadRepo(session)
    small = await repo.read_printed_pictures(
        user_id=user, edition_id=small_id, version=CURRENT_VERSION
    )
    big = await repo.read_printed_pictures(user_id=user, edition_id=big_id, version=CURRENT_VERSION)
    assert small == big
    assert len(small) == 2
    received = (
        await repo.read_edition(user_id=user, edition_id=big_id, version=CURRENT_VERSION) or {}
    )
    assert {"plan_index_rows", "read_generation"} <= set(received)
    assert "composer_plan" not in received and "page_plan" not in received
    transport = cast("Any", client._transport)
    sync_engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    statements: list[str] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        lowered = statement.lower()
        if any(
            table in lowered
            for table in ("editions", "edition_items", "edition_page_plans", "read_clearings")
        ):
            statements.append(statement)

    for edition_id in (small_id, big_id):
        statements.clear()
        event.listen(sync_engine, "before_cursor_execute", capture)
        try:
            response = await client.get(f"/v1/editions/{edition_id}")
        finally:
            event.remove(sync_engine, "before_cursor_execute", capture)
        assert response.status_code == 200, response.text
        assert response.json()["owed_pictures"] == 1
        assert len(statements) == 3
