"""The read-only why ledger over HTTP and on the preview wire."""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.curated.styles import load_style
from app.services.compose import ComposeService
from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.edition_lookup_fixtures import NOW, payload
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.manifest_rows import manifest_json
from tests.preview_fixtures import auth_cookie, curated_paper
from tests.preview_fixtures import client as client
from tests.support import make_user

pytestmark = pytest.mark.slow
STYLE = load_style()


async def _seed_edition_with_reasons(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    _, version_id = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id="entry-1",
        title="Harbour note",
        url="https://example.test/harbour",
        published_at=NOW - timedelta(hours=1),
        payload=payload("Harbour note"),
    )
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count,"
            " cut_window_count, cut_seen_count)"
            " VALUES (:e, :p, :u, 1, :d, :c, 'manual', CAST(:s AS jsonb), CAST(:f AS jsonb),"
            " '{}'::jsonb, 'curated/13', 13, 'page-plan/13', CAST(:m AS jsonb), 1, 0, 0)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "u": user_id,
            "d": NOW.date(),
            "c": NOW,
            "s": json.dumps(
                {
                    "engine": "curated",
                    "style": {"name": STYLE.name, "version": STYLE.version},
                    "frames": [],
                }
            ),
            "f": json.dumps(
                {
                    "alpha": {
                        "source_id": str(source_id),
                        "name": "Reader Label",
                        "stated_name": "Publisher Label",
                        "state": "failed",
                        "reason": {"kind": "fetch", "code": "timeout", "params": {}},
                        "fresh": False,
                        "tags": ["private-tag"],
                    },
                    "other": {"name": "Other Outlet"},
                }
            ),
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=profile_id,
                number=1,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version="curated/13",
                plan_schema_version=13,
                renderer_version="page-plan/13",
            ),
        },
    )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons) VALUES (:e, :u, 'read', 0, :v, CAST(:r AS jsonb))"
        ),
        {
            "e": edition_id,
            "u": user_id,
            "v": version_id,
            "r": json.dumps(
                [
                    {"kind": "signal", "code": "favourite", "params": {"who": "Mara Okonkwo"}},
                    {"kind": "editor", "code": "printed", "params": {"section": "read"}},
                ]
            ),
        },
    )
    await session.commit()
    return profile_id, edition_id, version_id


async def _snapshot_rows(session: AsyncSession, edition_id: uuid.UUID) -> tuple[Any, Any]:
    edition = await session.scalar(
        text("SELECT row_to_json(e)::text FROM editions e WHERE e.id = :e"), {"e": edition_id}
    )
    items = await session.scalar(
        text(
            "SELECT COALESCE(json_agg(row_to_json(i) ORDER BY i.position), '[]'::json)::text"
            " FROM edition_items i WHERE i.edition_id = :e"
        ),
        {"e": edition_id},
    )
    return edition, items


async def _mutating_statements(
    client: httpx.AsyncClient, request: Any
) -> tuple[httpx.Response, list[str]]:
    transport = cast("Any", client._transport)
    engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    captured: list[str] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        lowered = statement.lstrip().lower()
        if lowered.startswith(("insert", "update", "delete", "create", "alter", "drop")):
            captured.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = await request()
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    return response, captured


async def test_why_reads_one_owned_frozen_edition_with_etag_and_never_writes(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile_id, edition_id, version_id = await _seed_edition_with_reasons(session, user_id=user)
    await auth_cookie(client, session, user)
    before = await _snapshot_rows(session, edition_id)

    response, writes = await _mutating_statements(
        client, lambda: client.get(f"/v1/editions/{edition_id}/why")
    )
    assert response.status_code == 200, response.text
    assert writes == []
    body = response.json()
    assert body["edition_id"] == str(edition_id)
    assert body["profile_id"] == str(profile_id)
    assert body["number"] == 1
    assert body["status"] == "ready"
    assert body["style"]["words_basis"] == "frozen_style"
    assert body["style"]["name"] == STYLE.name
    assert body["style"]["version"] == STYLE.version
    assert body["style"]["engine"] == "curated"
    assert {one["option_id"] for one in body["rules"]["options"]} == {
        option.option_id for option in STYLE.options
    }
    controls = {one["control"]: one for one in body["rules"]["controls"]}
    assert controls["Favourites"]["owner"] == "reader"
    assert controls["Favourites"]["codes"] == ["favourite"]
    entry = body["items"][0]
    assert entry["item_id"] is not None
    assert entry["item_version_id"] == str(version_id)
    assert entry["section_key"] == "read"
    assert entry["position"] == 0
    assert entry["title"] == "Harbour note"
    assert entry["url"] == "https://example.test/harbour"
    resolved = {one["code"]: one for one in entry["reasons"]}
    assert resolved["favourite"]["sentence"] == "You marked Mara Okonkwo as a favourite."
    assert resolved["favourite"]["control"] == "Favourites"
    assert resolved["favourite"]["control_owner"] == "reader"
    assert resolved["favourite"]["gaps"] == []
    assert resolved["printed"]["sentence"] is None
    assert resolved["printed"]["gaps"][0]["code"] == "no_style_words"
    assert resolved["printed"]["gaps"][0]["params"] == {"code": "printed"}
    source = entry["source"]
    assert source["alias"] == "alpha"
    assert source["label"] == "Reader Label"
    facts = {(one["owner"], one["field"]): one for one in source["facts"]}
    assert facts[("publisher", "stated_name")]["value"] == "Publisher Label"
    assert facts[("publisher", "stated_name")]["verified"] is False
    assert facts[("tea", "state")]["value"] == "failed"
    assert "source_check_failed" in [gap["code"] for gap in entry["gaps"]]
    assert "private-tag" not in response.text
    assert "Other Outlet" not in response.text
    etag = response.headers["etag"]
    assert etag.startswith('W/"') and etag.endswith('"')
    assert "private" in response.headers["cache-control"]
    assert "accept-encoding" in response.headers.get("vary", "").lower()

    again = await client.get(
        f"/v1/editions/{edition_id}/why",
        headers={"if-none-match": etag},
    )
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == etag
    assert await _snapshot_rows(session, edition_id) == before

    stranger = await make_user(session)
    await auth_cookie(client, session, stranger)
    foreign = await client.get(f"/v1/editions/{edition_id}/why")
    assert foreign.status_code == 404
    assert foreign.json()["code"] == "not_found"
    unknown = await client.get(f"/v1/editions/{uuid.uuid4()}/why")
    assert unknown.status_code == 404
    client.cookies.clear()
    anonymous = await client.get(f"/v1/editions/{edition_id}/why")
    assert anonymous.status_code == 401
    assert await _snapshot_rows(session, edition_id) == before


async def test_why_uses_the_real_composed_edition_and_latest_source_run(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile_id = await curated_paper(session, user)
    source_id = await session.scalar(
        text(
            "SELECT ps.source_id FROM paper_sources ps JOIN papers p ON p.id = ps.paper_id"
            " WHERE p.id = :p AND p.user_id = :u"
        ),
        {"p": profile_id, "u": user},
    )
    await session.execute(
        text("UPDATE sources SET stated_name = 'Daily Miracle' WHERE id = :s AND user_id = :u"),
        {"s": source_id, "u": user},
    )
    await session.execute(
        text(
            "INSERT INTO source_runs (user_id, source_id, started_at, finished_at, status,"
            " error_code) VALUES (:u, :s, :a, :a, 'failed', 'timeout')"
        ),
        {"u": user, "s": source_id, "a": NOW},
    )
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    await auth_cookie(client, session, user)

    response = await client.get(f"/v1/editions/{edition_id}/why")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["items"]
    entry = body["items"][0]
    assert entry["reasons"]
    assert all(one["kind"] and one["code"] for one in entry["reasons"])
    assert entry["source"] is not None
    facts = {(one["owner"], one["field"]): one for one in entry["source"]["facts"]}
    assert facts[("publisher", "stated_name")]["value"] == "Daily Miracle"
    assert facts[("tea", "state")]["value"] == "failed"
    assert any(gap["code"] == "source_check_failed" for gap in entry["gaps"])


async def test_preview_carries_the_same_read_only_ledger_and_still_writes_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)
    counts = {
        "editions": text("SELECT count(*) FROM editions WHERE user_id = :u"),
        "edition_items": text("SELECT count(*) FROM edition_items WHERE user_id = :u"),
        "edition_cuts": text("SELECT count(*) FROM edition_cuts WHERE user_id = :u"),
        "edition_page_plans": text("SELECT count(*) FROM edition_page_plans WHERE user_id = :u"),
    }
    before = {
        table: int(await session.scalar(statement, {"u": user}) or 0)
        for table, statement in counts.items()
    }
    response, writes = await _mutating_statements(
        client, lambda: client.post(f"/v1/profiles/{profile}/editions/preview", json={})
    )
    assert response.status_code == 200, response.text
    assert writes == []
    body = response.json()
    why = body["why"]
    assert why["style"]["words_basis"] == "frozen_style"
    assert len(why["items"]) == len(body["items"])
    assert [one["item_id"] for one in why["items"]] == [one["item_id"] for one in body["items"]]
    assert why["rules"]["options"]
    assert all(entry["source"] is not None for entry in why["items"])
    for entry in why["items"]:
        for one in entry["reasons"]:
            assert one["sentence"] is not None or one["gaps"]
    after = {
        table: int(await session.scalar(statement, {"u": user}) or 0)
        for table, statement in counts.items()
    }
    assert after == before
