"""Proof 3 scheduler/date policy witnesses on disposable Postgres and real compose."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

import app.services.jobs as jobs_module
from app.core.scheduler_policy import SchedulerPolicy
from app.curated.contracts.schedule import compute_next_compose_at
from app.db import Database
from app.services.compose import ComposeService
from app.services.jobs import COMPOSE, enqueue, enqueue_compose
from app.services.scheduler import schedule_due
from app.worker import work_tick
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.scheduler_park import park_due_profiles, unpark_profiles
from tests.support import make_user

pytestmark = pytest.mark.slow

LEAD = timedelta(minutes=15)
POLICY = SchedulerPolicy(lead=LEAD)
NY = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5, 6, 7],
    "time": "07:00",
    "timezone": "America/New_York",
}


def _entry(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


@pytest.fixture(name="park")
async def only_our_paper_is_due(database: Database) -> AsyncIterator[None]:
    parked = await park_due_profiles(database)
    try:
        yield
    finally:
        await unpark_profiles(database, parked)


async def _paper(
    session: AsyncSession,
    *,
    schedule: dict,
    next_compose_at: datetime,
    item_time: datetime,
) -> uuid.UUID:
    user = await make_user(session)
    paper = await seed_profile(
        session, user_id=user, schedule=schedule, next_compose_at=next_compose_at
    )
    source = await seed_source(session, user_id=user, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user, profile_id=paper, source_id=source, alias="alpha")
    await seed_item(
        session,
        user_id=user,
        source_id=source,
        external_id=f"e-{uuid.uuid4().hex[:8]}",
        title="Harbour note",
        url="https://example.test/harbour",
        published_at=item_time,
        payload=_entry("Harbour note"),
    )
    return paper


async def _jobs(session: AsyncSession, paper: uuid.UUID, kind: str | None = None) -> list[dict]:
    query = (
        "SELECT kind, state, run_at, payload, dedupe_key FROM jobs"
        " WHERE payload->>'profile_id' = :p"
    )
    params: dict[str, object] = {"p": str(paper)}
    if kind is not None:
        query += " AND kind = :k"
        params["k"] = kind
    rows = await session.execute(text(query + " ORDER BY kind, id"), params)
    return [dict(row) for row in rows.mappings()]


async def _next(session: AsyncSession, paper: uuid.UUID) -> datetime | None:
    return await session.scalar(
        text("SELECT next_compose_at FROM papers WHERE id = :p"), {"p": paper}
    )


async def _editions(session: AsyncSession, paper: uuid.UUID) -> list[dict]:
    rows = await session.execute(
        text(
            "SELECT number, local_date, composed_at, trigger FROM editions"
            " WHERE paper_id = :p ORDER BY number"
        ),
        {"p": paper},
    )
    return [dict(row) for row in rows.mappings()]


async def test_grace_boundary_is_exact_and_one_second_past_is_catchup(
    park: None, session: AsyncSession
) -> None:
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    on_time = await _paper(
        session, schedule=NY, next_compose_at=slot, item_time=slot - timedelta(hours=1)
    )
    await schedule_due(session, now=slot + POLICY.grace, policy=POLICY)
    compose = (await _jobs(session, on_time, COMPOSE))[0]
    assert compose["payload"]["trigger"] == "schedule"
    assert compose["run_at"] == slot + POLICY.grace

    late_slot = slot + timedelta(days=1)
    late = await _paper(
        session,
        schedule=NY,
        next_compose_at=late_slot,
        item_time=late_slot - timedelta(hours=1),
    )
    await schedule_due(session, now=late_slot + POLICY.grace + timedelta(seconds=1), policy=POLICY)
    late_jobs = await _jobs(session, late)
    assert [j["kind"] for j in late_jobs] == ["compose", "ingest"]
    awarded = late_jobs[0]["payload"]["trigger"]
    assert awarded == "catchup"


async def test_dst_gap_and_fold_through_disposable_database(park: None, database: Database) -> None:
    gap_schedule = {**NY, "time": "02:30"}
    gap_slot = compute_next_compose_at(gap_schedule, datetime(2026, 3, 8, 5, 0, tzinfo=UTC))
    assert gap_slot is not None
    assert gap_slot == datetime(2026, 3, 8, 7, 0, tzinfo=UTC)
    async with database.session_factory() as s:
        gap_paper = await _paper(
            s,
            schedule=gap_schedule,
            next_compose_at=gap_slot,
            item_time=gap_slot - timedelta(hours=1),
        )
        await s.commit()
    now = gap_slot - timedelta(minutes=10)
    await work_tick(database.session_factory, "w-gap", now)
    await work_tick(database.session_factory, "w-gap", gap_slot)
    async with database.session_factory() as s:
        editions = await _editions(s, gap_paper)
        jobs = await _jobs(s, gap_paper)
        next_slot = await _next(s, gap_paper)
    assert [(e["local_date"], e["trigger"]) for e in editions] == [(date(2026, 3, 8), "schedule")]
    assert editions[0]["composed_at"] == gap_slot
    assert len(jobs) == 2
    assert next_slot == compute_next_compose_at(gap_schedule, gap_slot)

    fold_schedule = {**NY, "time": "01:30"}
    fold_slot = compute_next_compose_at(fold_schedule, datetime(2026, 11, 1, 4, 0, tzinfo=UTC))
    assert fold_slot is not None
    assert fold_slot == datetime(2026, 11, 1, 5, 30, tzinfo=UTC)
    async with database.session_factory() as s:
        fold_paper = await _paper(
            s,
            schedule=fold_schedule,
            next_compose_at=fold_slot,
            item_time=fold_slot - timedelta(hours=1),
        )
        await s.commit()
    await work_tick(database.session_factory, "w-fold", fold_slot - timedelta(minutes=10))
    await work_tick(database.session_factory, "w-fold", fold_slot)
    async with database.session_factory() as s:
        fold_editions = await _editions(s, fold_paper)
        fold_next = await _next(s, fold_paper)
    assert [(e["local_date"], e["trigger"]) for e in fold_editions] == [
        (date(2026, 11, 1), "schedule")
    ]
    assert fold_next == datetime(2026, 11, 2, 6, 30, tzinfo=UTC)
    assert fold_next != datetime(2026, 11, 1, 6, 30, tzinfo=UTC)


async def test_midnight_slot_23_59_dates_late_catchup_and_manual_editions(
    park: None, database: Database
) -> None:
    schedule = {**NY, "time": "23:59"}
    # why: 23:59 Oct 13 slot composes at 00:10 Oct 14 in New York · proof3
    slot = datetime(2026, 10, 14, 3, 59, tzinfo=UTC)
    late_compose = datetime(2026, 10, 14, 4, 10, tzinfo=UTC)
    async with database.session_factory() as s:
        scheduled = await _paper(
            s,
            schedule=schedule,
            next_compose_at=slot,
            item_time=slot - timedelta(minutes=30),
        )
        await s.commit()
    await work_tick(database.session_factory, "w-late", slot - timedelta(minutes=10))
    await work_tick(database.session_factory, "w-late", late_compose)
    async with database.session_factory() as s:
        editions = await _editions(s, scheduled)
    assert [(e["local_date"], e["trigger"], e["composed_at"]) for e in editions] == [
        (date(2026, 10, 13), "schedule", late_compose)
    ]

    # why: missed Oct 12 23:59 New York slot catches up after midnight · proof3
    missed_slot = datetime(2026, 10, 13, 3, 59, tzinfo=UTC)
    async with database.session_factory() as s:
        missed = await _paper(
            s,
            schedule=schedule,
            next_compose_at=missed_slot,
            item_time=late_compose - timedelta(hours=2),
        )
        await s.commit()
    await work_tick(database.session_factory, "w-catchup", late_compose)
    await work_tick(database.session_factory, "w-catchup", late_compose)
    async with database.session_factory() as s:
        caught = await _editions(s, missed)
    assert [(e["local_date"], e["trigger"], e["composed_at"]) for e in caught] == [
        (date(2026, 10, 12), "catchup", late_compose)
    ]

    async with database.session_factory() as s:
        manual = await _paper(
            s,
            schedule=schedule,
            next_compose_at=datetime(2026, 10, 20, 11, 0, tzinfo=UTC),
            item_time=late_compose - timedelta(minutes=30),
        )
        user_id = await s.scalar(text("SELECT user_id FROM papers WHERE id = :p"), {"p": manual})
        await enqueue_compose(
            s, user_id=user_id, profile_id=manual, slot="manual", now=late_compose
        )
        await s.commit()
    await work_tick(database.session_factory, "w-manual", late_compose)
    async with database.session_factory() as s:
        manual_editions = await _editions(s, manual)
    assert [(e["local_date"], e["trigger"]) for e in manual_editions] == [
        (date(2026, 10, 14), "manual")
    ]


async def test_duplicate_ticks_write_one_pair_and_one_edition(
    park: None, database: Database
) -> None:
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    now = slot - timedelta(minutes=10)
    async with database.session_factory() as s:
        paper = await _paper(
            s, schedule=NY, next_compose_at=slot, item_time=slot - timedelta(hours=1)
        )
        await schedule_due(s, now=now, policy=POLICY)
        await schedule_due(s, now=now, policy=POLICY)
        await s.commit()
    await work_tick(database.session_factory, "w-dup", now)
    await work_tick(database.session_factory, "w-dup", slot)
    await work_tick(database.session_factory, "w-dup", slot)
    async with database.session_factory() as s:
        jobs = await _jobs(s, paper)
        editions = await _editions(s, paper)
    assert len(jobs) == 2
    assert len(editions) == 1


async def test_crash_after_commit_before_finish_replays_the_prior_edition(
    park: None, database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    first_now = slot + timedelta(minutes=5)
    async with database.session_factory() as s:
        paper = await _paper(
            s,
            schedule=NY,
            next_compose_at=datetime(2026, 10, 20, 11, 0, tzinfo=UTC),
            item_time=slot - timedelta(hours=1),
        )
        user_id = await s.scalar(text("SELECT user_id FROM papers WHERE id = :p"), {"p": paper})
        job_id = await enqueue(
            s,
            kind=COMPOSE,
            user_id=user_id,
            profile_id=paper,
            slot=slot.isoformat(),
            run_at=slot,
            payload={
                "trigger": "schedule",
                "slot": slot.isoformat(),
                "timezone": "America/New_York",
            },
        )
        await s.commit()
    original = jobs_module.finish_job

    async def lose_finish(*_args: object, **_kwargs: object) -> bool:
        return False

    monkeypatch.setattr("app.services.jobs.finish_job", lose_finish)
    await work_tick(database.session_factory, "w-crash", first_now)
    monkeypatch.setattr("app.services.jobs.finish_job", original)
    async with database.session_factory() as s:
        before = await _editions(s, paper)
        state = await s.scalar(text("SELECT state FROM jobs WHERE id = :id"), {"id": job_id})
    assert len(before) == 1
    assert before[0]["composed_at"] == first_now
    assert before[0]["local_date"] == date(2026, 10, 13)
    assert state == "running"
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE papers SET schedule = CAST(:s AS jsonb) WHERE id = :p"),
            {"s": json.dumps({**NY, "timezone": "Asia/Tokyo"}), "p": paper},
        )
        await s.commit()
    await work_tick(database.session_factory, "w-crash", slot + timedelta(minutes=30))
    await work_tick(database.session_factory, "w-crash", slot + timedelta(minutes=40))
    async with database.session_factory() as s:
        after = await _editions(s, paper)
        state = await s.scalar(text("SELECT state FROM jobs WHERE id = :id"), {"id": job_id})
        result = await s.scalar(text("SELECT result FROM jobs WHERE id = :id"), {"id": job_id})
    assert after == before
    assert len(after) == 1
    assert state == "succeeded"
    assert result["edition_id"]


async def test_publication_retry_keeps_first_facts_across_clock_zone_and_trigger(
    session: AsyncSession,
) -> None:
    slot = datetime(2026, 10, 14, 3, 59, tzinfo=UTC)
    now = datetime(2026, 10, 14, 4, 10, tzinfo=UTC)
    user = await make_user(session)
    paper = await seed_profile(session, user_id=user, schedule=NY, next_compose_at=slot)
    source = await seed_source(session, user_id=user, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user, profile_id=paper, source_id=source, alias="alpha")
    await seed_item(
        session,
        user_id=user,
        source_id=source,
        external_id="retry-1",
        title="Retry story",
        url="https://example.test/retry",
        published_at=now - timedelta(minutes=30),
        payload=_entry("Retry story"),
    )
    await session.commit()
    first = await ComposeService(session).compose(
        paper,
        now=now,
        trigger="schedule",
        slot=slot,
        pinned_timezone="America/New_York",
        request_key="job:99",
    )
    await session.commit()
    first_rows = await _editions(session, paper)
    await session.execute(
        text("UPDATE papers SET schedule = CAST(:s AS jsonb) WHERE id = :p"),
        {"s": json.dumps({**NY, "timezone": "Asia/Tokyo"}), "p": paper},
    )
    second = await ComposeService(session).compose(
        paper,
        now=now + timedelta(hours=5),
        trigger="catchup",
        slot=slot + timedelta(hours=1),
        pinned_timezone="Asia/Tokyo",
        request_key="job:99",
    )
    await session.commit()
    rows = await _editions(session, paper)
    assert second == first
    assert rows == first_rows
    assert len(rows) == 1
    assert rows[0]["local_date"] == date(2026, 10, 13)
    assert rows[0]["trigger"] == "schedule"
    assert rows[0]["composed_at"] == now
