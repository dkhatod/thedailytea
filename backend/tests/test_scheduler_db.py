"""The scheduler: papers composed at the times their owners chose (TASK-U0003).

docs/composition.md §1 and §7, docs/user-flows.md §2, decision 6. **Written
before the implementation.**

- A paper is due when `next_compose_at - lead <= now`. The tick enqueues an
  ingest job at `slot - lead` (never before now) and a compose job at the
  slot, then advances `next_compose_at` to the slot after, in one
  transaction.
- A slot already passed when the tick first sees it (the worker was down)
  gives ONE `catchup` ingest+compose now; the next slot is the next future
  one. No backfill.
- A scheduled compose that starts more than the lead time after its slot is
  labelled `catchup` too.
- The scheduler alone owns `next_compose_at`: compose does not move it.

The scheduler sweeps every user's papers, so these tests share the database
with other rows. Assertions only look at this test's own rows.

Marked `slow`: needs `TEST_DATABASE_URL`.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.schedule import compute_next_compose_at
from app.db import Database
from app.plugins.host import LoadedPlugin
from app.services.scheduler import catchup_grace, schedule_due
from app.worker import work_tick
from tests.compose_fixtures import seed_profile
from tests.feeds import FakeWeb, feed, sign_up
from tests.support import make_user

pytestmark = pytest.mark.slow

LEAD = timedelta(minutes=15)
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
            "SELECT kind, run_at, payload, dedupe_key FROM jobs"
            " WHERE payload->>'profile_id' = :p ORDER BY kind"
        ),
        {"p": str(profile_id)},
    )
    return [dict(r) for r in rows.mappings()]


async def _next(session: AsyncSession, profile_id: uuid.UUID) -> datetime | None:
    return await session.scalar(
        text("SELECT next_compose_at FROM profiles WHERE id = :p"), {"p": profile_id}
    )


async def _paper(session: AsyncSession, next_compose_at: datetime | None) -> uuid.UUID:
    user = await make_user(session)
    return await seed_profile(
        session, user_id=user, schedule=WEEKDAYS_7AM, next_compose_at=next_compose_at
    )


# --- schedule_due ------------------------------------------------------------


async def test_a_paper_inside_the_lead_window_gets_ingest_then_compose(
    session: AsyncSession,
) -> None:
    paper = await _paper(session, SLOT)
    await schedule_due(session, now=NOW, lead=LEAD)

    compose, ingest = await _jobs(session, paper)  # sorted by kind
    assert ingest["kind"] == "ingest"
    assert ingest["run_at"] == NOW  # slot - lead
    assert compose["kind"] == "compose"
    assert compose["run_at"] == SLOT
    assert compose["payload"]["trigger"] == "schedule"
    assert compose["payload"]["slot"] == SLOT.isoformat()
    assert await _next(session, paper) == NEXT


async def test_ingest_never_runs_before_now(session: AsyncSession) -> None:
    # The tick came late into the lead window: ingest now, compose on time.
    paper = await _paper(session, SLOT)
    late = SLOT - timedelta(minutes=4)
    await schedule_due(session, now=late, lead=LEAD)

    compose, ingest = await _jobs(session, paper)  # sorted by kind
    assert ingest["run_at"] == late
    assert compose["run_at"] == SLOT
    assert compose["payload"]["trigger"] == "schedule"


async def test_a_paper_before_its_lead_window_is_left_alone(session: AsyncSession) -> None:
    paper = await _paper(session, SLOT)
    await schedule_due(session, now=SLOT - LEAD - timedelta(seconds=1), lead=LEAD)

    assert await _jobs(session, paper) == []
    assert await _next(session, paper) == SLOT


async def test_missed_slots_give_one_catchup_and_the_next_future_slot(
    session: AsyncSession,
) -> None:
    # The worker was down from Friday to Tuesday 10:45 UTC: four slots missed.
    paper = await _paper(session, datetime(2026, 10, 9, 11, 0, tzinfo=UTC))
    await schedule_due(session, now=NOW, lead=LEAD)

    jobs = await _jobs(session, paper)
    assert [j["kind"] for j in jobs] == ["compose", "ingest"]
    compose = jobs[0]
    assert compose["payload"]["trigger"] == "catchup"
    assert all(j["run_at"] == NOW for j in jobs)
    # Today's 07:00 EDT has not happened yet: it is the next slot.
    assert await _next(session, paper) == SLOT


async def test_a_slot_only_just_passed_is_still_on_time(session: AsyncSession) -> None:
    # A tick a few seconds after the slot is the scheduler's own latency, not
    # downtime. Within the grace, the edition is `schedule`, run now.
    paper = await _paper(session, SLOT)
    now = SLOT + timedelta(seconds=30)
    await schedule_due(session, now=now, lead=LEAD)

    compose = next(j for j in await _jobs(session, paper) if j["kind"] == "compose")
    assert compose["payload"]["trigger"] == "schedule"
    assert compose["run_at"] == now


async def test_scheduling_twice_does_not_duplicate_jobs(session: AsyncSession) -> None:
    paper = await _paper(session, SLOT)
    await schedule_due(session, now=NOW, lead=LEAD)
    await schedule_due(session, now=NOW + timedelta(minutes=1), lead=LEAD)

    assert len(await _jobs(session, paper)) == 2


async def test_archived_papers_and_disabled_users_are_skipped(session: AsyncSession) -> None:
    archived = await _paper(session, SLOT)
    await session.execute(
        text("UPDATE profiles SET archived_at = now() WHERE id = :p"), {"p": archived}
    )
    disabled = await _paper(session, SLOT)
    await session.execute(
        text(
            "UPDATE users SET disabled_at = now()"
            " WHERE id = (SELECT user_id FROM profiles WHERE id = :p)"
        ),
        {"p": disabled},
    )
    await schedule_due(session, now=NOW, lead=LEAD)

    assert await _jobs(session, archived) == []
    assert await _jobs(session, disabled) == []


async def test_a_paper_with_no_next_slot_is_seeded_without_a_catchup(
    session: AsyncSession,
) -> None:
    # Papers created before the scheduler existed have NULL. They start at
    # their next future slot; there is nothing to catch up on.
    paper = await _paper(session, None)
    await schedule_due(session, now=NOW - timedelta(hours=1), lead=LEAD)

    assert await _next(session, paper) == SLOT
    assert await _jobs(session, paper) == []


@pytest.mark.parametrize(
    "bad",
    [
        {"schema": 1, "time": "nope"},
        {**WEEKDAYS_7AM, "timezone": "Mars/Olympus"},  # finding L: invalid timezone
    ],
)
async def test_a_malformed_schedule_is_skipped_not_fatal(
    session: AsyncSession, bad: dict, caplog: pytest.LogCaptureFixture
) -> None:
    # One bad paper is skipped and logged; every other paper still gets its
    # edition (principle 4: fail small).
    user = await make_user(session)
    broken = await seed_profile(session, user_id=user, schedule=bad, next_compose_at=SLOT)
    good = await _paper(session, SLOT)
    await schedule_due(session, now=NOW, lead=LEAD)

    assert await _jobs(session, broken) == []
    assert await _next(session, broken) is None
    assert len(await _jobs(session, good)) == 2
    assert "malformed schedule" in caplog.text


def test_catchup_grace_has_a_floor() -> None:
    # With lead 0 every tick would be "late"; the floor absorbs tick latency.
    assert catchup_grace(timedelta(0)) == timedelta(minutes=5)
    assert catchup_grace(LEAD) == LEAD


# --- End to end through work_tick -------------------------------------------


#: Far enough that no test slot can reach it: a parked profile is not due.
PARKED = datetime(2099, 1, 1, tzinfo=UTC)


async def park_due_profiles(database: Database) -> list[tuple[uuid.UUID, datetime]]:
    """Move every due profile out of reach, and report what was moved.

    `work_tick` has no paper scope: it schedules every due profile in the shared
    test database. A profile left due by another test is ingested with *our* plugin
    mapping, raises `plugin_crash` for each of its sources, and failed
    `test_on_time_paper_ingests_early_and_composes_at_the_slot` about one run in
    twenty.
    """
    async with database.session_factory() as session:
        rows = (
            await session.execute(
                text(
                    "SELECT id, next_compose_at FROM profiles"
                    " WHERE next_compose_at IS NOT NULL AND next_compose_at < :parked"
                ),
                {"parked": PARKED},
            )
        ).all()
        if rows:
            await session.execute(
                text(
                    "UPDATE profiles SET next_compose_at = :parked"
                    " WHERE next_compose_at IS NOT NULL AND next_compose_at < :parked"
                ),
                {"parked": PARKED},
            )
            await session.commit()
    return [(row[0], row[1]) for row in rows]


async def unpark_profiles(
    database: Database, parked: list[tuple[uuid.UUID, datetime]]
) -> None:
    """Put the parked slots back exactly as they were."""
    if not parked:
        return
    # One executemany, not a statement per row: the shared database can hold
    # hundreds of leftovers, and a round trip each made teardown take seconds.
    # Compare-and-set, not a blind write: a row that something else changed while
    # it was parked keeps that newer state, and the test cannot resurrect a slot
    # it no longer owns.
    async with database.session_factory() as session:
        await session.execute(
            text(
                "UPDATE profiles SET next_compose_at = :w"
                " WHERE id = :i AND next_compose_at = :parked"
            ),
            [{"w": when, "i": paper_id, "parked": PARKED} for paper_id, when in parked],
        )
        await session.commit()


@pytest.fixture(autouse=True)
async def only_our_paper_is_due(database: Database) -> AsyncIterator[None]:
    """Park every other profile that is due, then put it back.

    `work_tick` has no paper scope: it schedules every due profile in the shared
    test database. A profile left due by another test is ingested with *our* plugin
    mapping, raises `plugin_crash` for each of its sources, and failed
    `test_on_time_paper_ingests_early_and_composes_at_the_slot` about one run in
    twenty. Parking the others makes the module's outcome depend only on the test.
    """
    parked = await park_due_profiles(database)
    try:
        yield
    finally:
        await unpark_profiles(database, parked)


async def _setup(api: httpx.AsyncClient, database: Database, users: list[str]) -> str:
    """A signed-in user who follows `demo`, with a weekday 07:00 NY schedule."""
    await sign_up(api, users)
    r = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert r.status_code == 201, r.text
    paper = (await api.get("/v1/profiles/default")).json()["id"]
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE profiles SET schedule = CAST(:s AS jsonb) WHERE id = :p"),
            {
                "s": '{"schema":1,"days":[1,2,3,4,5],"time":"07:00","timezone":"America/New_York"}',
                "p": paper,
            },
        )
        await s.commit()
    return paper


async def _set_next(database: Database, paper: str, at: datetime) -> None:
    async with database.session_factory() as s:
        await s.execute(
            text("UPDATE profiles SET next_compose_at = :t WHERE id = :p"), {"t": at, "p": paper}
        )
        await s.commit()


async def _editions(api: httpx.AsyncClient, paper: str) -> list[dict]:
    return (await api.get(f"/v1/profiles/{paper}/editions")).json()["items"]


async def _trigger(database: Database, edition_id: str) -> str:
    async with database.session_factory() as s:
        return await s.scalar(text("SELECT trigger FROM editions WHERE id = :e"), {"e": edition_id})


async def _tick(
    database: Database, web: FakeWeb, plugins: dict[str, LoadedPlugin], now: datetime
) -> None:
    async with web.client() as http:
        await work_tick(
            database.session_factory, "test-worker", now, plugins=plugins, http=http, lead=LEAD
        )


async def test_on_time_paper_ingests_early_and_composes_at_the_slot(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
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
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    await _set_next(database, paper, datetime(2026, 10, 9, 11, 0, tzinfo=UTC))

    for minute in range(3):  # ingest, then compose, then nothing more
        await _tick(database, web, plugins, NOW + timedelta(minutes=minute))
    editions = await _editions(api, paper)
    assert len(editions) == 1
    assert await _trigger(database, editions[0]["id"]) == "catchup"


async def test_a_compose_run_long_after_its_slot_is_labelled_catchup(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    await _set_next(database, paper, SLOT)

    await _tick(database, web, plugins, NOW)  # queued on time ...
    await _tick(database, web, plugins, SLOT + timedelta(hours=2))  # ... run at 09:00
    editions = await _editions(api, paper)
    assert len(editions) == 1
    assert await _trigger(database, editions[0]["id"]) == "catchup"


async def test_ingest_skips_a_source_fetched_inside_the_lead_window(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    # A successful run five minutes ago: the source is fresh.
    async with database.session_factory() as s:
        await s.execute(
            text(
                "INSERT INTO source_runs (source_id, user_id, status, started_at, finished_at)"
                " SELECT ps.source_id, ps.user_id, 'ok', :t, :t FROM profile_sources ps"
                " WHERE ps.profile_id = :p"
            ),
            {"t": datetime.now(UTC) - timedelta(minutes=5), "p": paper},
        )
        await s.commit()
    await _set_next(database, paper, datetime.now(UTC) + timedelta(minutes=10))

    await _tick(database, web, plugins, datetime.now(UTC))
    assert web.requests == []


async def test_manual_compose_leaves_the_schedule_alone(
    api: httpx.AsyncClient,
    database: Database,
    web: FakeWeb,
    plugins: dict[str, LoadedPlugin],
    users: list[str],
) -> None:
    paper = await _setup(api, database, users)
    web.bodies["demo.substack.com"] = feed(("one", "First post"))
    future = datetime.now(UTC) + timedelta(days=1)
    await _set_next(database, paper, future)

    r = await api.post(f"/v1/profiles/{paper}/editions")
    assert r.status_code == 202, r.text
    await _tick(database, web, plugins, datetime.now(UTC))
    assert len(await _editions(api, paper)) == 1
    async with database.session_factory() as s:
        assert await _next(s, uuid.UUID(paper)) == future


def test_next_after_the_slot_matches_the_slot_function() -> None:
    # The scheduler advances with the same function the API shows (rule L).
    assert compute_next_compose_at(WEEKDAYS_7AM, SLOT) == NEXT


async def test_parking_keeps_a_foreign_due_paper_out_of_the_schedule(
    database: Database,
) -> None:
    """The isolation the slot test depends on, tested without a whole tick.

    A profile is moved out of the scheduler's horizon, so `schedule_due` cannot
    enqueue a job for it, and unparking restores the exact slot afterwards.
    """
    async with database.session_factory() as session:
        user_id = (
            await session.execute(
                text(
                    "INSERT INTO users (username, password_hash, role)"
                    " VALUES (:u, 'x', 'user') RETURNING id"
                ),
                {"u": f"u{uuid.uuid4().hex[:12]}"},
            )
        ).scalar_one()
        paper = await seed_profile(
            session, user_id=user_id, next_compose_at=SLOT
        )
        await session.commit()

    parked = await park_due_profiles(database)
    try:
        async with database.session_factory() as session:
            await schedule_due(session, now=SLOT, lead=timedelta())
            jobs = (
                await session.execute(
                    text("SELECT count(*) FROM jobs WHERE user_id = :u"), {"u": user_id}
                )
            ).scalar_one()
            await session.rollback()
        assert jobs == 0, "a parked profile must not be scheduled"
    finally:
        await unpark_profiles(database, parked)

    async with database.session_factory() as session:
        when = (
            await session.execute(
                text("SELECT next_compose_at FROM profiles WHERE id = :p"), {"p": paper}
            )
        ).scalar_one()
        assert when == SLOT, "unparking restored the slot exactly"
        await session.execute(text("DELETE FROM profiles WHERE id = :p"), {"p": paper})
        await session.execute(text("DELETE FROM users WHERE id = :u"), {"u": user_id})
        await session.commit()
