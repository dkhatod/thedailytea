"""Proof 3 D5-A zone-edit policy on disposable Postgres and real ASGI."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text

from app.core.scheduler_policy import DEFAULT_POLICY
from app.curated.contracts.schedule import next_slot, parse_schedule
from app.db import Database
from app.services.jobs import COMPOSE, INGEST, enqueue, enqueue_compose
from app.services.scheduler import schedule_due
from app.worker import work_tick
from tests.clock_fakes import FixedClock
from tests.compose_fixtures import link_source, seed_item, seed_source
from tests.feeds import sign_up
from tests.fixtures_app import app_client
from tests.manifest_rows import manifest_json
from tests.scheduler_park import park_due_profiles, unpark_profiles

pytestmark = pytest.mark.slow

NY = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5, 6, 7],
    "time": "07:00",
    "timezone": "America/New_York",
}


@pytest.fixture(name="park")
async def only_our_paper_is_due(database: Database) -> AsyncIterator[None]:
    parked = await park_due_profiles(database)
    try:
        yield
    finally:
        await unpark_profiles(database, parked)


@asynccontextmanager
async def _client(database: Database, clock: FixedClock) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database, clock=clock) as client:
        yield client


async def _paper_for_user(
    database: Database, user_id: uuid.UUID, *, schedule: dict, next_compose_at: datetime
) -> uuid.UUID:
    async with database.session_factory() as s:
        paper = await s.scalar(
            text(
                "INSERT INTO papers (user_id, name, schedule, next_compose_at)"
                " VALUES (:u, 'Paper', CAST(:s AS jsonb), :n) RETURNING id"
            ),
            {"u": user_id, "s": json.dumps(schedule), "n": next_compose_at},
        )
        await s.commit()
    return paper


async def _user_id(database: Database, paper: str) -> uuid.UUID:
    async with database.session_factory() as s:
        return (
            await s.execute(text("SELECT user_id FROM papers WHERE id = :p"), {"p": paper})
        ).scalar_one()


async def _set_schedule(
    database: Database, paper: str, schedule: dict, next_compose_at: datetime
) -> None:
    async with database.session_factory() as s:
        await s.execute(
            text(
                "UPDATE papers SET schedule = CAST(:s AS jsonb), next_compose_at = :n WHERE id = :p"
            ),
            {"s": json.dumps(schedule), "n": next_compose_at, "p": paper},
        )
        await s.commit()


async def _active_jobs(database: Database, paper: str) -> list[dict]:
    async with database.session_factory() as s:
        rows = await s.execute(
            text(
                "SELECT id, kind, state, dedupe_key, payload FROM jobs"
                " WHERE payload->>'profile_id' = :p AND state IN ('pending', 'running')"
                " ORDER BY id"
            ),
            {"p": paper},
        )
        return [dict(row) for row in rows.mappings()]


async def _seed_printable(database: Database, paper: str, *, at: datetime) -> None:
    user_id = await _user_id(database, paper)
    payload: dict[str, object] = {
        "title": "Harbour note",
        "summary": "Harbour note: the board met.",
        "author": "Ana Ruiz",
        "body": [
            {"kind": "paragraph", "text": "Harbour note: the board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }
    async with database.session_factory() as s:
        source = await seed_source(s, user_id=user_id, alias="alpha")
        await s.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
        await link_source(
            s, user_id=user_id, profile_id=uuid.UUID(paper), source_id=source, alias="alpha"
        )
        await seed_item(
            s,
            user_id=user_id,
            source_id=source,
            external_id="zone-entry",
            title="Harbour note",
            url="https://example.test/harbour",
            published_at=at,
            payload=payload,
        )
        await s.commit()


async def _insert_old_edition(database: Database, paper: str, *, local_date: date) -> uuid.UUID:
    user_id = await _user_id(database, paper)
    async with database.session_factory() as s:
        edition = uuid.uuid4()
        at = datetime(2026, 10, 12, 11, 0, tzinfo=UTC)
        await s.execute(
            text(
                "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
                " style_snapshot, source_snapshot, composition_plan, composition_version,"
                " plan_schema_version, renderer_version, artifact_manifest, page_count,"
                " cut_window_count, cut_seen_count, user_id)"
                " VALUES (:e, :p, 1, :d, :at, 'schedule', CAST('{}' AS jsonb),"
                " CAST('{}' AS jsonb), CAST('{}' AS jsonb), 'curated/14', 14,"
                " 'page-plan/14', CAST(:m AS jsonb), 1, 0, 0, :u)"
            ),
            {
                "e": edition,
                "p": paper,
                "d": local_date,
                "at": at,
                "u": user_id,
                "m": manifest_json(
                    edition_id=edition,
                    paper_id=uuid.UUID(paper),
                    local_date=local_date,
                    composed_at=at,
                    trigger="schedule",
                    composition_version="curated/14",
                    plan_schema_version=14,
                    renderer_version="page-plan/14",
                ),
            },
        )
        await s.commit()
    return edition


async def test_zone_edit_preserves_old_edition_supersedes_pending_pair_and_leaves_manual(
    database: Database, users: list[str]
) -> None:
    # why: 2026-10-13 10:45Z is 06:45 New York and 19:45 Tokyo · proof3
    now = datetime(2026, 10, 13, 10, 45, tzinfo=UTC)
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        await sign_up(client, users)
        paper = (await client.get("/v1/papers/default")).json()["id"]
        await _set_schedule(database, paper, NY, slot)
        old_edition = await _insert_old_edition(database, paper, local_date=date(2026, 10, 12))
        async with database.session_factory() as s:
            await schedule_due(s, now=now, policy=DEFAULT_POLICY)
            user_id = await s.scalar(text("SELECT user_id FROM papers WHERE id = :p"), {"p": paper})
            manual_id = await enqueue_compose(
                s, user_id=user_id, profile_id=uuid.UUID(paper), slot="manual", now=now
            )
            await s.commit()
        assert len(await _active_jobs(database, paper)) == 3
        response = await client.patch("/v1/me", json={"timezone": "Asia/Tokyo"})
        assert response.status_code == 200, response.text
        assert response.json()["timezone"] == "Asia/Tokyo"

    async with database.session_factory() as s:
        schedule_row = (
            (
                await s.execute(
                    text("SELECT schedule, next_compose_at FROM papers WHERE id = :p"),
                    {"p": paper},
                )
            )
            .mappings()
            .one()
        )
        edition_row = (
            (
                await s.execute(
                    text("SELECT local_date, composed_at, trigger FROM editions WHERE id = :e"),
                    {"e": old_edition},
                )
            )
            .mappings()
            .one()
        )
    assert schedule_row["schedule"]["timezone"] == "Asia/Tokyo"
    tokyo = parse_schedule(schedule_row["schedule"])
    assert schedule_row["next_compose_at"] == next_slot(tokyo, now)
    assert edition_row["local_date"] == date(2026, 10, 12)
    assert edition_row["composed_at"] == datetime(2026, 10, 12, 11, 0, tzinfo=UTC)
    remaining = await _active_jobs(database, paper)
    assert [job["id"] for job in remaining] == [manual_id]
    assert remaining[0]["payload"]["trigger"] == "manual"


async def test_zone_edit_pins_running_scheduled_job_to_old_slot_and_zone(
    park: None, database: Database, users: list[str]
) -> None:
    now = datetime(2026, 10, 13, 23, 0, tzinfo=UTC)
    # why: 23:05Z is 19:05 Oct 13 NY and 08:05 Oct 14 Tokyo · proof3
    slot = datetime(2026, 10, 13, 23, 5, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        await sign_up(client, users)
        paper = (await client.get("/v1/papers/default")).json()["id"]
        await _set_schedule(database, paper, NY, slot + timedelta(days=1))
        await _seed_printable(database, paper, at=slot - timedelta(hours=1))
        user_id = await _user_id(database, paper)
        async with database.session_factory() as s:
            job_id = await enqueue(
                s,
                kind=COMPOSE,
                user_id=user_id,
                profile_id=uuid.UUID(paper),
                slot=slot.isoformat(),
                run_at=slot,
                payload={
                    "trigger": "schedule",
                    "slot": slot.isoformat(),
                    "timezone": "America/New_York",
                },
            )
            await s.execute(
                text(
                    "UPDATE jobs SET state = 'running', locked_by = 'w', locked_at = :t,"
                    " attempts = 1 WHERE id = :id"
                ),
                {"t": now, "id": job_id},
            )
            await s.commit()
        response = await client.patch("/v1/me", json={"timezone": "Asia/Tokyo"})
        assert response.status_code == 200, response.text
        jobs = await _active_jobs(database, paper)
        assert [(j["id"], j["state"], j["payload"]["timezone"]) for j in jobs] == [
            (job_id, "running", "America/New_York")
        ]
    await work_tick(database.session_factory, "w-zone", now + timedelta(minutes=15))
    await work_tick(database.session_factory, "w-zone", now + timedelta(minutes=20))
    async with database.session_factory() as s:
        editions = (
            (
                await s.execute(
                    text(
                        "SELECT local_date, trigger, composed_at, number FROM editions"
                        " WHERE paper_id = :p ORDER BY number"
                    ),
                    {"p": paper},
                )
            )
            .mappings()
            .all()
        )
    assert [(e["local_date"], e["trigger"]) for e in editions] == [(date(2026, 10, 13), "schedule")]


async def test_a_half_pending_pair_refuses_the_zone_edit_with_typed_conflict(
    database: Database, users: list[str]
) -> None:
    now = datetime(2026, 10, 13, 10, 45, tzinfo=UTC)
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        await sign_up(client, users)
        paper = (await client.get("/v1/papers/default")).json()["id"]
        await _set_schedule(database, paper, NY, slot)
        user_id = await _user_id(database, paper)
        async with database.session_factory() as s:
            orphan = await enqueue(
                s,
                kind=INGEST,
                user_id=user_id,
                profile_id=uuid.UUID(paper),
                slot=slot.isoformat(),
                run_at=now,
                payload={},
            )
            await s.commit()
        response = await client.patch("/v1/me", json={"timezone": "Asia/Tokyo"})
        assert response.status_code == 409, response.text
        assert response.json()["code"] == "pending_job_conflict"
        me = await client.get("/v1/me")
        assert me.json()["timezone"] == "UTC"
        schedule = await client.get(f"/v1/papers/{paper}/schedule")
        assert schedule.json()["timezone"] == "America/New_York"
        jobs = await _active_jobs(database, paper)
        assert [j["id"] for j in jobs] == [orphan]


async def test_malformed_stored_schedule_refuses_zone_edit_typed(
    database: Database, users: list[str]
) -> None:
    now = datetime(2026, 10, 13, 10, 45, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        await sign_up(client, users)
        paper = (await client.get("/v1/papers/default")).json()["id"]
        await _set_schedule(
            database, paper, {**NY, "timezone": "Mars/Olympus"}, now + timedelta(hours=1)
        )
        response = await client.patch("/v1/me", json={"timezone": "Asia/Tokyo"})
        assert response.status_code == 409, response.text
        assert response.json()["code"] == "schedule_unavailable"
        assert (await client.get("/v1/me")).json()["timezone"] == "UTC"


async def test_finished_ingest_with_pending_future_compose_is_superseded_whole(
    database: Database, users: list[str]
) -> None:
    now = datetime(2026, 10, 13, 10, 45, tzinfo=UTC)
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    async with _client(database, FixedClock(now)) as client:
        await sign_up(client, users)
        paper = (await client.get("/v1/papers/default")).json()["id"]
        await _set_schedule(database, paper, NY, slot)
        user_id = await _user_id(database, paper)
        async with database.session_factory() as s:
            ingest_id = await enqueue(
                s,
                kind=INGEST,
                user_id=user_id,
                profile_id=uuid.UUID(paper),
                slot=slot.isoformat(),
                run_at=now,
                payload={},
            )
            compose_id = await enqueue(
                s,
                kind=COMPOSE,
                user_id=user_id,
                profile_id=uuid.UUID(paper),
                slot=slot.isoformat(),
                run_at=slot,
                payload={"trigger": "schedule", "slot": slot.isoformat()},
            )
            await s.execute(
                text("UPDATE jobs SET state = 'succeeded' WHERE id = :id"), {"id": ingest_id}
            )
            await s.commit()
        response = await client.patch("/v1/me", json={"timezone": "Asia/Tokyo"})
        assert response.status_code == 200, response.text
        assert await _active_jobs(database, paper) == []
        async with database.session_factory() as s:
            compose_state = await s.scalar(
                text("SELECT state FROM jobs WHERE id = :id"), {"id": compose_id}
            )
            ingest_state = await s.scalar(
                text("SELECT state FROM jobs WHERE id = :id"), {"id": ingest_id}
            )
        assert compose_state is None
        assert ingest_state == "succeeded"
