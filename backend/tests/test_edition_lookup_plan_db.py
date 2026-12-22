"""The lookup snapshot race and its PostgreSQL access plan."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db import to_sync_url
from app.repositories.edition_lookup import EditionLookupRepo
from tests.compose_fixtures import seed_profile
from tests.db_server import db_url
from tests.edition_lookup_fixtures import (
    NOW,
    REASONS,
    auth,
    domain_statements,
    seed_edition,
    seed_versions,
)
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.support import make_user

pytestmark = pytest.mark.slow


async def test_lookup_publish_race_is_one_coherent_snapshot(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    for number in (1, 2, 3):
        await seed_edition(
            session,
            user_id=user,
            profile_id=profile,
            number=number,
            composed_at=NOW + timedelta(minutes=number),
        )
    await auth(client, session, user)
    new_id = uuid.uuid4()
    sync_engine = create_engine(to_sync_url(db_url()))

    def publish() -> None:
        with sync_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO editions (id, profile_id, number, local_date, composed_at,"
                    " trigger, status, frozen_layout, frozen_sources, composer_version,"
                    " user_id) VALUES (:e, :p, 4, :d, :c, 'manual', 'ready', '{}'::jsonb,"
                    " '{}'::jsonb, 'curated/5', :u)"
                ),
                {
                    "e": new_id,
                    "p": profile,
                    "d": NOW.date(),
                    "c": NOW + timedelta(minutes=10),
                    "u": user,
                },
            )

    try:
        async with domain_statements(client, monkeypatch, on_after=publish) as statements:
            response = await client.get(f"/v1/profiles/{profile}/editions/by-number/3")
    finally:
        sync_engine.dispose()
    assert response.status_code == 200, response.text
    assert len(statements) == 1
    body = response.json()
    numbers = [row["number"] for row in body["recent"]]
    assert numbers == sorted(numbers, reverse=True)
    if 4 in numbers:
        assert body["next"] is not None
        assert body["next"]["id"] == str(new_id)
        assert body["next"]["number"] == 4
        assert numbers == [4, 3, 2, 1]
    else:
        assert body["next"] is None
        assert numbers == [3, 2, 1]


async def test_lookup_plan_seeks_indexes_without_history_scan(
    session: AsyncSession,
) -> None:

    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    versions = await seed_versions(session, user_id=user, count=3)
    await session.execute(
        text(
            "INSERT INTO editions (profile_id, number, local_date, composed_at, trigger,"
            " status, frozen_layout, frozen_sources, composer_version, cut_window_count,"
            " cut_seen_count, user_id)"
            " SELECT :p, n, :d, :now - (1600 - n) * interval '1 minute', 'manual', 'ready',"
            " '{}'::jsonb, '{}'::jsonb, 'curated/5', n, n, :u"
            " FROM generate_series(1, 1500) AS n"
        ),
        {"p": profile, "d": NOW.date(), "now": NOW, "u": user},
    )
    for position, version in enumerate(versions):
        await session.execute(
            text(
                "INSERT INTO edition_items (edition_id, section_key, position, item_version_id,"
                " reasons, user_id) SELECT e.id, 'lead', :pos, :v, CAST(:r AS jsonb), :u"
                " FROM editions e WHERE e.profile_id = :p"
            ),
            {"pos": position, "v": version, "r": REASONS, "u": user, "p": profile},
        )
    await session.execute(
        text(
            "INSERT INTO edition_cuts (edition_id, section_key, item_version_id, reasons, user_id)"
            " SELECT e.id, 'lead', :v, CAST(:r AS jsonb), :u"
            " FROM editions e WHERE e.profile_id = :p"
        ),
        {"v": versions[0], "r": REASONS, "u": user, "p": profile},
    )
    for table in ("editions", "edition_items", "edition_cuts"):
        await session.execute(text(f"ANALYZE {table}"))

    engine = cast("AsyncEngine", session.bind).sync_engine
    captured: list[tuple[str, dict[str, Any]]] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        captured.append((statement, dict(parameters)))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        rows = await EditionLookupRepo(session).opening(
            profile_id=profile, user_id=user, number=100, recent_limit=100
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert len(captured) == 1
    statement, parameters = captured[0]
    assert len(rows) <= 103
    assert len({row["id"] for row in rows}) == len(rows)
    match = next(row for row in rows if row["is_match"])
    assert match["number"] == 100
    assert match["item_count"] == 3
    assert match["cut_count"] == 1
    assert {row["number"] for row in rows if row["is_previous"]} == {99}
    assert {row["number"] for row in rows if row["is_next"]} == {101}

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
    indexes = {node.get("Index Name") for node in nodes if node.get("Index Name")}
    assert "editions_profile_id_number_key" in indexes
    assert "editions_list_idx" in indexes
    assert "editions_id_user_id_key" in indexes
    assert "edition_items_edition_id_section_key_position_key" in indexes
    assert "edition_cuts_edition_idx" in indexes
    scanned = {node.get("Relation Name") for node in nodes if node.get("Node Type") == "Seq Scan"}
    assert not ({"editions", "edition_items", "edition_cuts"} & scanned)
    recent_scans = [
        node
        for node in nodes
        if node.get("Index Name") == "editions_list_idx"
        and node.get("Node Type") in ("Index Scan", "Index Only Scan")
    ]
    assert recent_scans
    assert all(node.get("Actual Rows", 0) <= 100 for node in recent_scans)

    miss_result = await connection.exec_driver_sql(
        "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + statement, {**parameters, "n": 99999}
    )
    miss_nodes = walk(miss_result.scalar_one()[0]["Plan"])
    assert not (
        {"editions", "edition_items", "edition_cuts"}
        & {node.get("Relation Name") for node in miss_nodes if node.get("Node Type") == "Seq Scan"}
    )
    assert all(
        node.get("Actual Rows", 0) == 0
        for node in miss_nodes
        if node.get("Relation Name") in ("editions", "edition_items", "edition_cuts")
    )
