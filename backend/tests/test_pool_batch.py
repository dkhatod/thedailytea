"""Batch pool writes in ingest (TASK-DK0111).

The batch — resolve every identity, read every latest hash, insert the
changed versions at once — must keep the per-item chain's contract: first
sight creates the identity, the latest hash decides the version diff,
duplicates inside one run keep the first, and `item_versions` is append-only.
"""

from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import LoadedPlugin
from app.plugins.sdk import PluginManifest
from app.repositories.pool import PoolRepository
from app.services.ingest import run_ingest
from tests.compose_fixtures import seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow


def _item(external_id: str, title: str, body: str) -> dict[str, object]:
    return {
        "type": "article",
        "schema_version": 1,
        "external_id": external_id,
        "title": title,
        "url": f"https://example.com/{external_id}",
        "payload": {"body": [{"kind": "paragraph", "text": body}]},
        # Fixed: the content hash covers published_at, so a new clock on every
        # call would make every re-fetch look changed.
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
    }


def _plugin(items: list[dict[str, object]]) -> LoadedPlugin:
    module = types.ModuleType("batchdemo")

    async def fetch(ctx: object, config: object) -> object:
        return items

    module.fetch = fetch  # type: ignore[attr-defined]
    return LoadedPlugin(
        manifest=PluginManifest(
            id="batchdemo",
            name="Batch Demo",
            version="1",
            sdk=">=1",
            # both: the guard under test must not be what refuses the event item
            produces=("article@1", "event@1"),
        ),
        module=module,
        source="builtin",
        path=Path("batchdemo"),
    )


async def _run(session: AsyncSession, user_id: uuid.UUID, source_id: uuid.UUID, items) -> None:
    async with httpx.AsyncClient() as http:
        await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"batchdemo": _plugin(list(items))},
            http=http,
        )
    await session.commit()


async def _titles(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    # A batched insert gives no id order, so callers compare as a multiset.
    rows = await session.execute(
        text("SELECT title FROM item_versions WHERE user_id = :u"),
        {"u": user_id},
    )
    return sorted(rows.scalars())


async def _source(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias="batch")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'batchdemo' WHERE id = :id"), {"id": source_id}
    )
    return source_id


async def test_a_run_appends_only_the_changed_versions(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)

    await _run(session, user_id, source_id, [_item("a", "A", "first"), _item("b", "B", "first")])
    assert await _titles(session, user_id) == ["A", "B"]

    # A re-fetched body writes nothing; a changed body appends one version.
    await _run(
        session,
        user_id,
        source_id,
        [_item("a", "A", "first"), _item("b", "B", "second")],
    )
    assert await _titles(session, user_id) == ["A", "B", "B"]


async def test_changed_event_time_appends_once(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)
    event = {
        **_item("event", "Event", "body"),
        "type": "event",
        "payload": {"starts_at": "2026-01-02T12:00:00Z"},
    }
    moved = {**event, "payload": {"starts_at": "2026-01-03T12:00:00Z"}}

    await _run(session, user_id, source_id, [event])
    await _run(session, user_id, source_id, [moved])
    await _run(session, user_id, source_id, [moved])
    rows = await session.execute(
        text(
            "SELECT payload->>'starts_at' FROM item_versions WHERE user_id = :u ORDER BY fetched_at"
        ),
        {"u": user_id},
    )
    assert list(rows.scalars()) == ["2026-01-02T12:00:00Z", "2026-01-03T12:00:00Z"]


async def test_a_duplicate_external_id_in_one_run_keeps_the_first(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)

    await _run(
        session,
        user_id,
        source_id,
        [_item("a", "A-one", "one"), _item("a", "A-two", "two")],
    )
    assert await _titles(session, user_id) == ["A-one"]


async def test_resolve_item_ids_creates_and_reuses(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await seed_source(session, user_id=user_id, alias="batch")
    repo = PoolRepository(session, user_id=user_id)

    first = await repo.resolve_item_ids(source_id, ["a", "b"])
    second = await repo.resolve_item_ids(source_id, ["b", "c"])

    assert len(first) == 2
    assert second["b"] == first["b"]
    assert "c" in second and "a" not in second
    assert await repo.resolve_item_ids(source_id, []) == {}


async def test_latest_hashes_reports_the_newest_and_omits_absent(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await seed_source(session, user_id=user_id, alias="batch")
    repo = PoolRepository(session, user_id=user_id)

    item_id = await repo.item_id(source_id, "a")
    await repo.insert_version(
        item_id=item_id,
        type="article",
        schema_version=1,
        title="old",
        url="https://example.com/a",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload={},
        content_hash=b"\x01" * 32,
        content_hash_version=1,
        fetched_at=datetime.now(UTC),
    )
    await repo.insert_version(
        item_id=item_id,
        type="article",
        schema_version=1,
        title="new",
        url="https://example.com/a",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload={},
        content_hash=b"\x02" * 32,
        content_hash_version=1,
        fetched_at=datetime.now(UTC),
    )

    hashes = await repo.latest_hashes([item_id])
    assert hashes == {item_id: b"\x02" * 32}
    assert await repo.latest_hashes([]) == {}


async def _revisions(session: AsyncSession, user_id: uuid.UUID) -> list[tuple[int, str]]:
    rows = await session.execute(
        text(
            "SELECT revision, title FROM item_versions WHERE user_id = :u"
            " ORDER BY item_id, revision"
        ),
        {"u": user_id},
    )
    return [(int(r[0]), str(r[1])) for r in rows]


async def test_revisions_follow_observation_order_including_reversion(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """Slice B: revisions are assigned in observation order (1:A, 2:B, 3:A
    again) and `latest` is revision order — never fetched_at/uuid ties."""
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)

    await _run(session, user_id, source_id, [_item("a", "A-first", "first")])
    await _run(session, user_id, source_id, [_item("a", "B-second", "second")])
    await _run(session, user_id, source_id, [_item("a", "A-first", "first")])

    assert await _revisions(session, user_id) == [
        (1, "A-first"),
        (2, "B-second"),
        (3, "A-first"),
    ]
    repo = PoolRepository(session, user_id=user_id)
    item_ids = await repo.resolve_item_ids(source_id, ["a"])
    assert await repo.latest_hashes(list(item_ids.values())) == {
        list(item_ids.values())[0]: await repo.latest_hash(list(item_ids.values())[0])
    }


async def test_concurrent_identical_batches_append_once(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """Slice B: two sessions storing the same batch concurrently append one
    version; the loser re-reads under the item lock and inserts nothing."""
    import asyncio

    from app.db import Database

    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)
    await _run(session, user_id, source_id, [_item("a", "A-first", "first")])

    entered = 0
    both_fetching = asyncio.Event()
    items = [_item("a", "B-second", "second")]

    def gated_plugin() -> LoadedPlugin:
        module = types.ModuleType("batchdemo")

        async def fetch(ctx: object, config: object) -> object:
            nonlocal entered
            entered += 1
            if entered >= 2:
                both_fetching.set()
            await asyncio.wait_for(both_fetching.wait(), timeout=10)
            return items

        module.fetch = fetch  # type: ignore[attr-defined]
        return LoadedPlugin(
            manifest=PluginManifest(
                id="batchdemo",
                name="Batch Demo",
                version="1",
                sdk=">=1",
                produces=("article@1", "event@1"),
            ),
            module=module,
            source="builtin",
            path=Path("batchdemo"),
        )

    async def store_once(database: Database) -> None:
        async with database.session_factory() as s, httpx.AsyncClient() as http:
            await run_ingest(
                s,
                user_id=user_id,
                source_id=source_id,
                plugins={"batchdemo": gated_plugin()},
                http=http,
            )
            await s.commit()

    database = Database(app_settings())
    try:
        await asyncio.gather(store_once(database), store_once(database))
    finally:
        await database.dispose()

    assert await _revisions(session, user_id) == [(1, "A-first"), (2, "B-second")]


async def test_stale_job_attempt_stores_nothing(
    session: AsyncSession, cleanup: list[uuid.UUID]
) -> None:
    """Slice B fence: a delayed duplicate delivered by a stale job attempt
    (reaped and reclaimed by another worker) inserts nothing; the current
    attempt stores normally."""
    user_id = await make_user(session)
    cleanup.append(user_id)
    source_id = await _source(session, user_id)
    await _run(session, user_id, source_id, [_item("a", "A-first", "first")])

    job_id = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, user_id, locked_by, attempts)"
            " VALUES ('ingest', '{}'::jsonb, 'running', :u, 'worker-1', 1) RETURNING id"
        ),
        {"u": user_id},
    )
    job_id = int(job_id.scalar_one())
    await session.commit()

    async def run_with(fence: tuple[int, str, int]) -> None:
        async with httpx.AsyncClient() as http:
            await run_ingest(
                session,
                user_id=user_id,
                source_id=source_id,
                plugins={"batchdemo": _plugin([_item("a", "B-second", "second")])},
                http=http,
                fence=fence,
            )
        await session.commit()

    await run_with((job_id, "worker-2", 1))  # reclaimed by another worker: stale
    assert await _titles(session, user_id) == ["A-first"]
    await run_with((job_id, "worker-1", 2))  # superseded attempt: stale
    assert await _titles(session, user_id) == ["A-first"]
    await run_with((job_id, "worker-1", 1))  # the current attempt stores
    assert await _titles(session, user_id) == ["A-first", "B-second"]
    assert await _revisions(session, user_id) == [(1, "A-first"), (2, "B-second")]
    # The storing run is provenance for the version it delivered.
    runs = await session.execute(
        text("SELECT source_run_id FROM item_versions WHERE user_id = :u ORDER BY revision"),
        {"u": user_id},
    )
    assert [r[0] is not None for r in runs] == [True, True]
