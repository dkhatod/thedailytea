"""The scheduler: papers composed at the times their owners chose (TASK-U0003).

A paper is due at `next_compose_at - lead`; a tick enqueues ingest and a slot
compose, then advances the slot in one transaction. A missed slot gets ONE
`catchup` pair, never a backfill; the scheduler alone owns `next_compose_at`.

DB cases request the `park` fixture; pure cases need no database.
Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.scheduler_policy import SchedulerPolicy
from app.curated.contracts.schedule import compute_next_compose_at
from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.jobs import INGEST, enqueue
from app.services.scheduler import schedule_due
from app.worker import work_tick
from tests.compose_fixtures import seed_profile
from tests.feeds import FakeWeb, feed, sign_up
from tests.scheduler_park import PARKED, park_due_profiles, unpark_profiles
from tests.support import make_user

pytestmark = pytest.mark.slow

LEAD = timedelta(minutes=15)
POLICY = SchedulerPolicy(lead=LEAD)
# Tuesday 2026-10-13 10:45 UTC = 06:45 in New York (EDT).
NOW = datetime(2026, 10, 13, 10, 45, tzinfo=UTC)
SLOT = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)  # 07:00 EDT
NEXT = datetime(2026, 10, 14, 11, 0, tzinfo=UTC)  # Wednesday 07:00 EDT
WEEKDAYS_7AM = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5],
    "time": "07:00",
    "timezone": "America/New_York",
}


async def _jobs(session: AsyncSession, profile_id: uuid.UUID) -> list[dict]:
    rows = await session.execute(
        text(
            "SELECT kind, run_at, payload FROM jobs WHERE payload->>'profile_id' = :p ORDER BY kind"
        ),
        {"p": str(profile_id)},
    )
    return [dict(r) for r in rows.mappings()]


async def _next(session: AsyncSession, profile_id: uuid.UUID) -> datetime | None:
    return await session.scalar(
        text("SELECT next_compose_at FROM papers WHERE id = :p"), {"p": profile_id}
    )


async def _paper(session: AsyncSession, next_compose_at: datetime | None) -> uuid.UUID:
    user = await make_user(session)
    return await seed_profile(
        session, user_id=user, schedule=WEEKDAYS_7AM, next_compose_at=next_compose_at
    )


# --- schedule_due ------------------------------------------------------------


async def test_a_paper_inside_the_lead_window_gets_ingest_then_compose(
    park: None,
    session: AsyncSession,
) -> None:
    paper = await _paper(session, SLOT)
    await schedule_due(session, now=NOW, policy=POLICY)

    compose, ingest = await _jobs(session, paper)  # sorted by kind
    assert ingest["kind"] == "ingest"
    assert ingest["run_at"] == NOW  # slot - lead
    assert compose["kind"] == "compose"
    assert compose["run_at"] == SLOT
    assert compose["payload"]["trigger"] == "schedule"
    assert compose["payload"]["slot"] == SLOT.isoformat()
    assert await _next(session, paper) == NEXT


async def test_ingest_never_runs_before_now(park: None, session: AsyncSession) -> None:
    # The tick came late into the lead window: ingest now, compose on time.
    paper = await _paper(session, SLOT)
    late = SLOT - timedelta(minutes=4)
    await schedule_due(session, now=late, policy=POLICY)

    compose, ingest = await _jobs(session, paper)  # sorted by kind
    assert ingest["run_at"] == late
    assert compose["run_at"] == SLOT
    assert compose["payload"]["trigger"] == "schedule"


async def test_a_paper_before_its_lead_window_is_left_alone(
    park: None,
    session: AsyncSession,
) -> None:
    paper = await _paper(session, SLOT)
    await schedule_due(session, now=SLOT - LEAD - timedelta(seconds=1), policy=POLICY)

    assert await _jobs(session, paper) == []
    assert await _next(session, paper) == SLOT


async def test_missed_slots_give_one_catchup_and_the_next_future_slot(
    park: None,
    session: AsyncSession,
) -> None:
    # The worker was down from Friday to Tuesday 10:45 UTC: four slots missed.
    paper = await _paper(session, datetime(2026, 10, 9, 11, 0, tzinfo=UTC))
    await schedule_due(session, now=NOW, policy=POLICY)

    jobs = await _jobs(session, paper)
    assert [j["kind"] for j in jobs] == ["compose", "ingest"]
    compose = jobs[0]
    assert compose["payload"]["trigger"] == "catchup"
    assert all(j["run_at"] == NOW for j in jobs)
    # Today's 07:00 EDT has not happened yet: it is the next slot.
    assert await _next(session, paper) == SLOT


async def test_a_slot_only_just_passed_is_still_on_time(park: None, session: AsyncSession) -> None:
    # A tick a few seconds after the slot is the scheduler's own latency, not
    # downtime. Within the grace, the edition is `schedule`, run now.
    paper = await _paper(session, SLOT)
    now = SLOT + timedelta(seconds=30)
    await schedule_due(session, now=now, policy=POLICY)

    compose = next(j for j in await _jobs(session, paper) if j["kind"] == "compose")
    assert compose["payload"]["trigger"] == "schedule"
    assert compose["run_at"] == now


async def test_scheduling_twice_does_not_duplicate_jobs(park: None, session: AsyncSession) -> None:
    paper = await _paper(session, SLOT)
    await schedule_due(session, now=NOW, policy=POLICY)
    await schedule_due(session, now=NOW + timedelta(minutes=1), policy=POLICY)

    assert len(await _jobs(session, paper)) == 2


async def test_archived_papers_and_disabled_users_are_skipped(
    park: None,
    session: AsyncSession,
) -> None:
    archived = await _paper(session, SLOT)
    await session.execute(
        text("UPDATE papers SET archived_at = now() WHERE id = :p"), {"p": archived}
    )
    disabled = await _paper(session, SLOT)
    await session.execute(
        text(
            "UPDATE users SET disabled_at = now()"
            " WHERE id = (SELECT user_id FROM papers WHERE id = :p)"
        ),
        {"p": disabled},
    )
    await schedule_due(session, now=NOW, policy=POLICY)

    assert await _jobs(session, archived) == []
    assert await _jobs(session, disabled) == []


async def test_a_paper_with_no_next_slot_is_left_unscheduled(
    park: None,
    session: AsyncSession,
) -> None:
    paper = await _paper(session, None)
    await schedule_due(session, now=NOW - timedelta(hours=1), policy=POLICY)

    assert await _next(session, paper) is None
    assert await _jobs(session, paper) == []


async def test_a_batch_of_due_papers_is_scheduled_in_bounded_statements(
    session: AsyncSession,
    database: Database,
) -> None:
    user = await make_user(session)
    papers = [
        await seed_profile(session, user_id=user, schedule=WEEKDAYS_7AM, next_compose_at=SLOT)
        for _ in range(25)
    ]
    await session.flush()
    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", capture)
    try:
        scheduled = await schedule_due(session, now=NOW, policy=POLICY)
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", capture)
    assert scheduled == len(papers)
    assert len(statements) <= 4
    assert not any("next_compose_at IS NULL" in statement for statement in statements)
    for paper in papers:
        jobs = await _jobs(session, paper)
        assert [job["kind"] for job in jobs] == ["compose", "ingest"]
        assert await _next(session, paper) == NEXT


async def test_a_batch_keeps_an_existing_active_job_for_the_same_slot(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    paper = await seed_profile(session, user_id=user, schedule=WEEKDAYS_7AM, next_compose_at=SLOT)
    existing = await enqueue(
        session,
        kind=INGEST,
        user_id=user,
        profile_id=paper,
        slot=SLOT.isoformat(),
        run_at=NOW,
    )
    assert await schedule_due(session, now=NOW, policy=POLICY) == 1
    rows = (
        await session.execute(
            text("SELECT id, kind FROM jobs WHERE payload->>'profile_id' = :p ORDER BY kind"),
            {"p": str(paper)},
        )
    ).all()
    assert sorted(row[1] for row in rows) == ["compose", "ingest"]
    assert [int(row[0]) for row in rows if row[1] == "ingest"] == [existing]


@pytest.mark.parametrize(
    "bad",
    [
        {"schema": 1, "time": "nope"},
        {**WEEKDAYS_7AM, "timezone": "Mars/Olympus"},  # finding L: invalid timezone
    ],
)
async def test_a_malformed_schedule_is_skipped_not_fatal(
    park: None,
    session: AsyncSession,
    bad: dict,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # One bad paper is skipped and logged; every other paper still gets its
    # edition (principle 4: fail small).
    user = await make_user(session)
    broken = await seed_profile(session, user_id=user, schedule=bad, next_compose_at=SLOT)
    good = await _paper(session, SLOT)
    await schedule_due(session, now=NOW, policy=POLICY)

    assert await _jobs(session, broken) == []
    assert await _next(session, broken) is None
    assert len(await _jobs(session, good)) == 2
    assert "malformed schedule" in caplog.text


# --- End to end through work_tick -------------------------------------------


@pytest.fixture(name="park")
async def only_our_paper_is_due(database: Database) -> AsyncIterator[None]:
    """Park due profiles; a leftover would be ingested with our plugin mapping."""
    parked = await park_due_profiles(database)
    try:
        yield
    finally:
        await unpark_profiles(database, parked)


@pytest.fixture()
async def foreign_paper(database: Database, cleanup: list[uuid.UUID]) -> AsyncIterator[uuid.UUID]:
    """Commit a due paper before parking; `cleanup` removes it afterwards."""
    async with database.session_factory() as session:
        user_id = await make_user(session)
        cleanup.append(user_id)
        paper = await seed_profile(session, user_id=user_id, next_compose_at=SLOT)
        await session.commit()
    yield paper


async def _setup(api: httpx.AsyncClient, database: Database, users: list[str], web: FakeWeb) -> str:
    """A signed-in user who follows `demo`, with a weekday 07:00 NY schedule."""
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 201, r.text
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    paper = (await api.get("/v1/papers/default")).json()["id"]
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE papers SET schedule = CAST(:s AS jsonb) WHERE id = :p"),
            {"s": json.dumps(WEEKDAYS_7AM), "p": paper},
        )
        await s.commit()
    return paper


async def _set_next(database: Database, paper: str, at: datetime) -> None:
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE papers SET next_compose_at = :t WHERE id = :p"),
            {"t": at, "p": paper},
        )
        await s.commit()


async def _editions(api: httpx.AsyncClient, paper: str) -> list[dict]:
    return (await api.get(f"/v1/papers/{paper}/editions")).json()["items"]


async def _trigger(database: Database, edition_id: str) -> str:
    async with database.session_factory() as s:
        return await s.scalar(text("SELECT trigger FROM editions WHERE id = :e"), {"e": edition_id})


async def _tick(
    database: Database, web: FakeWeb, plugins: dict[str, LoadedPlugin], now: datetime
) -> None:
    factory = database.session_factory
    async with web.client() as http:
        await work_tick(factory, "test-worker", now, plugins=plugins, http=http, policy=POLICY)


async def test_on_time_paper_ingests_early_and_composes_at_the_slot(
    park: None,
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users, web)
    await _set_next(database, paper, SLOT)

    await _tick(database, web, plugins, NOW)  # 06:45: schedule + ingest
    assert web.requests == ["demo.substack.com"]
    assert await _editions(api, paper) == []  # compose waits for its slot

    await _tick(database, web, plugins, SLOT)  # 07:00: compose, no re-fetch
    assert web.requests == ["demo.substack.com"]
    editions = await _editions(api, paper)
    assert len(editions) == 1
    assert editions[0]["item_count"] == 1
    assert await _trigger(database, editions[0]["id"]) == "schedule"


async def test_worker_down_for_days_composes_one_catchup(
    park: None,
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users, web)
    await _set_next(database, paper, datetime(2026, 10, 9, 11, 0, tzinfo=UTC))

    for minute in range(3):  # ingest, then compose, then nothing more
        await _tick(database, web, plugins, NOW + timedelta(minutes=minute))
    editions = await _editions(api, paper)
    assert len(editions) == 1
    assert await _trigger(database, editions[0]["id"]) == "catchup"


async def test_a_compose_run_long_after_its_slot_is_labelled_catchup(
    park: None,
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users, web)
    await _set_next(database, paper, SLOT)

    await _tick(database, web, plugins, NOW)  # queued on time ...
    await _tick(database, web, plugins, SLOT + timedelta(hours=2))  # ... run at 09:00
    editions = await _editions(api, paper)
    assert len(editions) == 1
    assert await _trigger(database, editions[0]["id"]) == "catchup"


async def test_ingest_skips_a_source_fetched_inside_the_lead_window(
    park: None,
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users, web)
    # A successful run five minutes ago: the source is fresh.
    async with database.session_factory() as s:
        await s.execute(
            text(
                "INSERT INTO source_runs (source_id, user_id, status, started_at, finished_at)"
                " SELECT ps.source_id, ps.user_id, 'ok', :t, :t FROM paper_sources ps"
                " WHERE ps.paper_id = :p"
            ),
            {"t": datetime.now(UTC) - timedelta(minutes=5), "p": paper},
        )
        await s.commit()
    await _set_next(database, paper, datetime.now(UTC) + timedelta(minutes=10))

    await _tick(database, web, plugins, datetime.now(UTC))
    assert web.requests == []


async def test_manual_compose_leaves_the_schedule_alone(
    park: None,
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users, web)
    future = datetime.now(UTC) + timedelta(days=1)
    await _set_next(database, paper, future)

    r = await api.post(f"/v1/papers/{paper}/editions")
    assert r.status_code == 202, r.text
    await _tick(database, web, plugins, datetime.now(UTC))
    assert len(await _editions(api, paper)) == 1
    async with database.session_factory() as s:
        assert await _next(s, uuid.UUID(paper)) == future


def test_next_after_the_slot_matches_the_slot_function() -> None:
    # The scheduler advances with the same function the API shows (rule L).
    assert compute_next_compose_at(WEEKDAYS_7AM, SLOT) == NEXT


async def test_parking_keeps_a_foreign_due_paper_out_of_the_schedule(
    park: None,
    database: Database,
    cleanup: list[uuid.UUID],
) -> None:
    """A parked profile is not scheduled, and unparking restores its slot."""
    async with database.session_factory() as session:
        user_id = await make_user(session)
        cleanup.append(user_id)
        paper = await seed_profile(session, user_id=user_id, next_compose_at=SLOT)
        await session.commit()

    parked = await park_due_profiles(database)
    try:
        async with database.session_factory() as session:
            await schedule_due(session, now=SLOT, policy=SchedulerPolicy(lead=timedelta()))
            jobs = await session.scalar(
                text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
            )
            await session.rollback()
        assert jobs == 0, "a parked profile must not be scheduled"
    finally:
        await unpark_profiles(database, parked)

    async with database.session_factory() as session:
        when = await _next(session, paper)
        assert when == SLOT, "unparking restored the slot exactly"


async def test_parking_fixture_parks_a_due_profile_before_a_scheduler_case(
    foreign_paper: uuid.UUID,
    session: AsyncSession,
    park: None,
) -> None:
    """The fixture parks a row created before it; without it the slot is due."""
    paper = foreign_paper
    assert await _next(session, paper) == PARKED
    await schedule_due(session, now=SLOT, policy=SchedulerPolicy(lead=timedelta()))
    assert await _jobs(session, paper) == []
