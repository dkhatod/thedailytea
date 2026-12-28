"""Reader open reads: one detail edition row read and grouped lookup counts."""

from __future__ import annotations

import uuid
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tests.compose_fixtures import seed_profile
from tests.edition_lookup_fixtures import (
    NOW,
    REASONS,
    auth,
    seed_cut,
    seed_edition,
    seed_placement,
    seed_versions,
)
from tests.manifest_rows import manifest_json
from tests.support import make_user

pytestmark = pytest.mark.slow


def _domain_statements(captured: list[str]) -> list[str]:
    return [
        " ".join(statement.split())
        for statement in captured
        if any(
            table in statement.lower()
            for table in ("editions", "edition_items", "edition_page_plans", "read_clearings")
        )
    ]


async def test_detail_folds_the_edition_row_into_its_open_read(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    versions = await seed_versions(session, user_id=user, count=2)
    edition_id = await seed_edition(
        session,
        user_id=user,
        profile_id=profile,
        number=1,
        cut_window_count=2,
        cut_seen_count=1,
    )
    await seed_placement(
        session, user_id=user, edition_id=edition_id, version_id=versions[0], position=0
    )
    await seed_cut(session, user_id=user, edition_id=edition_id, item_version_id=versions[0])
    await session.commit()
    await auth(client, session, user)

    transport = cast("Any", client._transport)
    engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    captured: list[str] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        captured.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = await client.get(
            f"/v1/editions/{edition_id}", headers={"accept-encoding": "identity"}
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    statements = _domain_statements(captured)
    assert response.status_code == 200, response.text
    assert len(statements) == 3, [s[:80] for s in statements]
    assert sum(" from editions" in s.lower() for s in statements) == 2
    body = response.json()
    assert body["id"] == str(edition_id)
    assert body["paper_id"] == str(profile)
    assert body["number"] == 1
    assert body["status"] == "ready"
    assert body["cut_window_count"] == 2
    assert body["cut_seen_count"] == 1
    assert [item["item_version_id"] for item in body["items"]] == [str(versions[0])]
    assert body["owed_pictures"] == 0
    assert body["plan_index_rows"] is None
    assert response.headers["etag"].startswith('W/"')
    etag = response.headers["etag"]

    conditional = await client.get(
        f"/v1/editions/{edition_id}",
        headers={"accept-encoding": "identity", "if-none-match": etag},
    )
    assert conditional.status_code == 304
    assert conditional.content == b""
    assert conditional.headers["etag"] == etag


async def test_detail_keeps_manifest_and_tenant_failures(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    owner = await make_user(session)
    profile = await seed_profile(session, user_id=owner)
    valid_id = await seed_edition(session, user_id=owner, profile_id=profile, number=1)
    invalid_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count)"
            " VALUES (:e, :p, :u, 2, :d, :c, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, 'curated/14', 14, 'page-plan/14', '{}'::jsonb, 1)"
        ),
        {
            "e": invalid_id,
            "p": profile,
            "u": owner,
            "d": NOW.date(),
            "c": NOW,
        },
    )
    stranger = await make_user(session)
    await session.commit()
    await auth(client, session, owner)

    invalid = await client.get(f"/v1/editions/{invalid_id}")
    assert invalid.status_code == 503
    assert invalid.json()["code"] == "edition_manifest_invalid"
    missing = await client.get(f"/v1/editions/{uuid.uuid4()}")
    assert missing.status_code == 404

    await auth(client, session, stranger)
    foreign = await client.get(f"/v1/editions/{valid_id}")
    assert foreign.status_code == 404


async def _seed_lookup_history(
    session: AsyncSession, *, user_id: uuid.UUID, profile: uuid.UUID
) -> None:
    versions = await seed_versions(session, user_id=user_id, count=4)
    await session.execute(
        text(
            "INSERT INTO editions (paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan,"
            " composition_version, plan_schema_version, renderer_version,"
            " artifact_manifest, page_count, cut_window_count, cut_seen_count)"
            " SELECT :p, :u, n, :d, :now - (1600 - n) * interval '1 minute', 'manual',"
            " '{}'::jsonb, '{}'::jsonb, '{}'::jsonb, 'curated/14', 14, 'page-plan/14',"
            " CAST(:m AS jsonb), 1, n, n"
            " FROM generate_series(1, 1500) AS n"
        ),
        {
            "p": profile,
            "d": NOW.date(),
            "now": NOW,
            "u": user_id,
            "m": manifest_json(
                edition_id=uuid.uuid4(),
                paper_id=profile,
                local_date=NOW.date(),
                composed_at=NOW,
                composition_version="curated/14",
                plan_schema_version=14,
                renderer_version="page-plan/14",
            ),
        },
    )
    for position, version in enumerate(versions):
        await session.execute(
            text(
                "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
                " item_version_id, reasons) SELECT e.id, :u, 'read', :pos, :v,"
                " CAST(:r AS jsonb) FROM editions e WHERE e.paper_id = :p AND e.user_id = :u"
                " AND (NOT CAST(:even_only AS boolean) OR e.number % 2 = 0)"
            ),
            {
                "pos": position,
                "v": version,
                "r": REASONS,
                "u": user_id,
                "p": profile,
                "even_only": position >= 3,
            },
        )
    await session.execute(
        text(
            "INSERT INTO edition_cuts (edition_id, user_id, rundown_group, item_version_id,"
            " reasons) SELECT e.id, :u, 'read', :v, CAST(:r AS jsonb)"
            " FROM editions e WHERE e.paper_id = :p AND e.user_id = :u"
        ),
        {"v": versions[0], "r": REASONS, "u": user_id, "p": profile},
    )
    await session.execute(
        text(
            "INSERT INTO edition_cuts (edition_id, user_id, rundown_group, item_version_id,"
            " reasons) SELECT e.id, :u, 'read', :v, CAST(:r AS jsonb)"
            " FROM editions e WHERE e.paper_id = :p AND e.user_id = :u AND e.number % 5 = 0"
        ),
        {"v": versions[1], "r": REASONS, "u": user_id, "p": profile},
    )
    for table in ("editions", "edition_items", "edition_cuts"):
        await session.execute(text(f"ANALYZE {table}"))


async def test_lookup_counts_aggregate_without_correlated_subplans(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    await _seed_lookup_history(session, user_id=user, profile=profile)
    await session.commit()
    await auth(client, session, user)

    transport = cast("Any", client._transport)
    engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    captured: list[tuple[str, dict[str, Any]]] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        lowered = statement.lower()
        if any(word in lowered for word in (" from editions", "edition_items", "edition_cuts")):
            captured.append((statement, dict(parameters)))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = await client.get(
            f"/v1/papers/{profile}/editions/by-number/100?limit=100",
            headers={"accept-encoding": "identity"},
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert response.status_code == 200, response.text
    assert len(captured) == 1, [statement[:80] for statement, _ in captured]
    statement, parameters = captured[0]
    body = response.json()
    assert body["edition"]["number"] == 100
    assert body["previous"]["number"] == 99
    assert body["next"]["number"] == 101
    assert [row["number"] for row in body["recent"]] == list(range(1500, 1400, -1))
    for row in [body["edition"], body["previous"], body["next"], *body["recent"]]:
        number = row["number"]
        assert row["item_count"] == 3 + (number % 2 == 0), number
        assert row["cut_count"] == 1 + (number % 5 == 0), number
    assert body["has_more"] is True

    connection = await session.connection()
    result = await connection.exec_driver_sql(
        "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + statement, parameters
    )
    plan = result.scalar_one()[0]["Plan"]

    def walk(node: dict[str, Any]) -> list[dict[str, Any]]:
        nodes = [node]
        for child in node.get("Plans", []):
            nodes.extend(walk(child))
        return nodes

    nodes = walk(plan)
    subplans = [node for node in nodes if node.get("Parent Relationship") == "SubPlan"]
    assert not subplans, [node.get("Subplan Name") for node in subplans]
    indexes = {node.get("Index Name") for node in nodes if node.get("Index Name")}
    assert {
        "editions_paper_id_number_key",
        "editions_list_idx",
        "editions_id_paper_id_user_id_key",
        "edition_items_edition_id_rundown_group_position_key",
        "edition_cuts_edition_user_idx",
    } <= indexes
    scanned = {node.get("Relation Name") for node in nodes if node.get("Node Type") == "Seq Scan"}
    assert not ({"editions", "edition_items", "edition_cuts"} & scanned)
