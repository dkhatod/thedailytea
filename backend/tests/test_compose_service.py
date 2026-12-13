"""ComposeService's transaction, numbering and scheduling invariants.

A new paper is composed by the curated engine (`profiles.composer = 'curated'`,
ADR-0089 §1), so what this file still owns is what lives outside either engine:
`compose()` is `persist(plan())` in ONE transaction (TASK-DK0003), edition
numbers are sequential and never reused (rule E, `SELECT ... FOR UPDATE` on the
profile row), one publication act with a request key writes one issue (slice C),
and compose leaves `next_compose_at` to the scheduler (rule L, TASK-U0003).

The legacy layout engine's guarantees — placement, pagination, the seen
watermark, contents pointers, section caps — died with the branch that produced
them; the curated path's own behaviour is proved in `test_curated_compose_db.py`.
The pool section is the read every engine uses, so its rules stay here.

Marked `slow`: one transaction, `FOR UPDATE` serialisation and the unique
`(profile_id, number)` are Postgres behaviour (TASK-0006 rules E and L).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user
from tests.test_pictures_api import _no_committed_row_leaks  # noqa: F401 - autouse fixture

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


# --- Legacy fixtures kept for their callers ---------------------------------
#
# `_paper` and `_compose` seed and compose a LEGACY paper, and ten legacy-engine
# test modules import them from here (`test_block_height`, `test_duplicate_release`,
# the `test_hand_back_*` and `test_dk0164_*` suites). They stay until those
# modules go with the engine; only the pool section below still calls `_paper`,
# because the pool read does not care which engine composes.


async def _paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    aliases: list[str] | None = None,
    layout: dict | None = None,
    tags: dict[str, tuple[str, ...]] | None = None,
) -> tuple[uuid.UUID, dict[str, uuid.UUID]]:
    """A profile plus one enabled source per alias. Returns (profile_id, {alias: source_id})."""
    profile = await seed_profile(session, user_id=user_id, layout=layout)
    sources: dict[str, uuid.UUID] = {}
    for alias in aliases or ["alpha"]:
        source_id = await seed_source(
            session, user_id=user_id, alias=alias, tags=(tags or {}).get(alias, ())
        )
        await link_source(
            session, user_id=user_id, profile_id=profile, source_id=source_id, alias=alias
        )
        sources[alias] = source_id
    return profile, sources


async def _compose(
    session: AsyncSession, profile_id: uuid.UUID, *, now: datetime = NOW
) -> uuid.UUID:
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile_id, now=now, trigger="manual")
    await session.commit()
    return edition_id


async def _rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(r) for r in result.mappings().all()]


# --- A curated paper, which is what a reader gets ---------------------------


def _feed_payload(title: str) -> dict[str, object]:
    """An entry the `rss` facts adapter reads: a body, a summary and a maker."""
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": NOW.isoformat(),
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def _curated_paper(session: AsyncSession, *, user_id: uuid.UUID, items: int = 3) -> uuid.UUID:
    """A curated paper with one `rss` source holding `items` entries. Returns its id.

    `seed_profile`/`seed_source` state the legacy defaults, so the two values the
    curated engine needs and no fixture names are set here: the engine, and a
    plugin id the facts builder has an adapter for.
    """
    profile = await seed_profile(session, user_id=user_id, composer="curated")
    source = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user_id, profile_id=profile, source_id=source, alias="alpha")
    for index in range(items):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user_id,
            source_id=source,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=_feed_payload(title),
        )
    await session.flush()
    return profile


# --- The edition is one INSERT (append-only) ---------------------------------


async def test_compose_never_updates_the_edition_row(session: AsyncSession) -> None:
    """`editions` is append-only: publication is a single INSERT.

    A test-only BEFORE UPDATE trigger stands in for a future database-level
    append-only guard. Composing must succeed under it — the cut counters and
    everything the page is drawn from are part of the insert, not post-insert
    UPDATEs.
    """
    user = await make_user(session)
    profile = await _curated_paper(session, user_id=user)
    await session.commit()
    await session.execute(
        text(
            "CREATE OR REPLACE FUNCTION _no_edition_update() RETURNS trigger"
            " LANGUAGE plpgsql AS $$ BEGIN"
            " RAISE EXCEPTION 'editions are append-only'; END $$"
        )
    )
    await session.execute(
        text(
            "CREATE TRIGGER _no_edition_update BEFORE UPDATE ON editions"
            " FOR EACH ROW EXECUTE FUNCTION _no_edition_update()"
        )
    )
    await session.commit()
    try:
        edition = await _compose(session, profile)
    finally:
        await session.rollback()
        await session.execute(text("DROP TRIGGER IF EXISTS _no_edition_update ON editions"))
        await session.execute(text("DROP FUNCTION IF EXISTS _no_edition_update()"))
        await session.commit()
    rows = await _rows(
        session,
        "SELECT page_count, composer_version, frozen_layout FROM editions WHERE id = :id",
        id=edition,
    )
    assert len(rows) == 1
    assert rows[0]["page_count"] >= 1
    assert rows[0]["composer_version"].startswith("curated/")
    assert rows[0]["frozen_layout"]["engine"] == "curated"


# --- Edition numbers (rule E) -----------------------------------------------


async def test_edition_numbers_are_sequential_and_never_reused(session: AsyncSession) -> None:
    user = await make_user(session)
    profile = await _curated_paper(session, user_id=user)
    first = await _compose(session, profile)
    second = await _compose(session, profile)

    numbers = await _rows(
        session,
        "SELECT number, composer_version FROM editions WHERE profile_id = :p ORDER BY number",
        p=profile,
    )
    assert [n["number"] for n in numbers] == [1, 2]
    # A curated paper must not quietly fall back to the engine being deleted.
    assert all(n["composer_version"].startswith("curated/") for n in numbers)
    assert first != second


async def test_concurrent_composes_of_one_profile_do_not_reuse_an_edition_number(
    session: AsyncSession, database: Database
) -> None:
    """Rule E: `FOR UPDATE` on the profile row serialises composes per paper."""
    import asyncio

    user = await make_user(session)
    profile = await _curated_paper(session, user_id=user)
    await session.commit()

    async def one_compose() -> None:
        async with database.session_factory() as s:
            from app.services.compose import ComposeService

            await ComposeService(s).compose(profile, now=NOW, trigger="manual")
            await s.commit()

    await asyncio.gather(one_compose(), one_compose())

    numbers = await _rows(
        session,
        "SELECT number FROM editions WHERE profile_id = :p ORDER BY number",
        p=profile,
    )
    assert [n["number"] for n in numbers] == [1, 2]


# --- One publication act, one issue (slice C) --------------------------------


async def test_publication_retry_with_same_request_key_returns_prior_edition(
    session: AsyncSession,
) -> None:
    """Retrying one publication act (same request key) after its commit returns
    the prior edition and writes no second issue."""
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile = await _curated_paper(session, user_id=user)
    await session.commit()

    first = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="job:1"
    )
    await session.commit()
    retried = await ComposeService(session).compose(
        profile, now=NOW, trigger="manual", request_key="job:1"
    )
    await session.commit()

    assert retried == first
    rows = await _rows(session, "SELECT id FROM editions WHERE profile_id = :p", p=profile)
    assert [str(r["id"]) for r in rows] == [str(first)]


async def test_concurrent_publishers_with_same_request_key_write_one_issue(
    session: AsyncSession, database: Database
) -> None:
    """Two publishers racing one act (same request key, separate sessions)
    produce exactly one edition; the loser returns the winner's."""
    import asyncio

    from app.services.compose import ComposeService

    user = await make_user(session)
    profile = await _curated_paper(session, user_id=user)
    await session.commit()

    async def publish() -> uuid.UUID:
        async with database.session_factory() as s:
            edition_id = await ComposeService(s).compose(
                profile, now=NOW, trigger="manual", request_key="job:1"
            )
            await s.commit()
            return edition_id

    first, second = await asyncio.gather(publish(), publish())
    assert first == second
    rows = await _rows(session, "SELECT id FROM editions WHERE profile_id = :p", p=profile)
    assert len(rows) == 1


# --- next_compose_at (rule L; TASK-U0003) ------------------------------------------


async def test_compose_leaves_next_compose_at_to_the_scheduler(session: AsyncSession) -> None:
    """Compose must not move the slot; the scheduler owns it (rule L, docs/composition.md).

    Filling a NULL slot is the scheduler's job, so the slot is seeded here and
    must come back exactly as it was.
    """
    user = await make_user(session)
    profile = await _curated_paper(session, user_id=user)
    slot = NOW + timedelta(days=2)
    await session.execute(
        text("UPDATE profiles SET next_compose_at = :at WHERE id = :p"),
        {"at": slot, "p": profile},
    )
    await _compose(session, profile)

    row = (await _rows(session, "SELECT next_compose_at FROM profiles WHERE id = :p", p=profile))[0]
    assert row["next_compose_at"] == slot


# --- The pool ---------------------------------------------------------------


async def test_the_pool_keeps_live_events_and_excludes_over_ones(
    session: AsyncSession,
) -> None:
    """An ended event must not re-surface from an old ingest row: the pool drops
    event items whose start is past the grace buffer, whatever the ranker would
    do with them. The rule is the composition layer's and reads the injected
    clock (ADR-0037), not `now()` in SQL."""
    from datetime import timedelta as _td

    from app.repositories.editions import EditionReadRepo

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    now = datetime.now(tz=UTC)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-over",
        title="Over event",
        url="https://a.example/over",
        published_at=None,
        item_type="event",
        payload={"starts_at": (now - _td(hours=24)).isoformat()},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-live",
        title="Live event",
        url="https://a.example/live",
        published_at=None,
        item_type="event",
        payload={"starts_at": (now + _td(hours=3)).isoformat()},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="a-plain",
        title="A plain article",
        url="https://a.example/1",
        published_at=now - _td(hours=1),
    )
    pool = (
        await EditionReadRepo(session).load_pool(
            profile_id=profile, user_id=user, source_ids=[sources["alpha"]], now=now
        )
    ).candidates
    titles = {c.title for c in pool}
    assert titles == {"Live event", "A plain article"}
    live = next(c for c in pool if c.title == "Live event")
    # The event carries its own time axis, so the window and the rankers read
    # the start, not the ingest time.
    assert live.ref.event_at is not None
    assert live.ref.clock == live.ref.event_at


async def test_a_drifted_event_payload_does_not_break_the_pool(
    session: AsyncSession,
) -> None:
    """A payload that is not a timestamp must not fail the read (the old SQL
    cast did): the item simply has no time axis."""
    from app.repositories.editions import EditionReadRepo

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    now = datetime.now(tz=UTC)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-drift",
        title="Drifted event",
        url="https://a.example/drift",
        published_at=None,
        item_type="event",
        payload={"starts_at": "soon"},
    )
    pool = (
        await EditionReadRepo(session).load_pool(
            profile_id=profile, user_id=user, source_ids=[sources["alpha"]], now=now
        )
    ).candidates
    assert [c.title for c in pool] == ["Drifted event"]
    assert pool[0].ref.event_at is None


async def test_an_upcoming_event_is_still_selectable_a_week_later(
    session: AsyncSession,
) -> None:
    """The review's finding 2: with an article clock, an upcoming event printed
    once and then fell out of every window forever. Its own start keeps it
    eligible until it happens (ADR-0037)."""
    from app.repositories.editions import EditionReadRepo

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"])
    first_seen = datetime.now(tz=UTC) - timedelta(days=7)
    starts = datetime.now(tz=UTC) + timedelta(days=14)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="e-upcoming",
        title="Upcoming event",
        url="https://a.example/upcoming",
        published_at=None,
        item_type="event",
        payload={"starts_at": starts.isoformat()},
        created_at=first_seen,
    )
    pool = (
        await EditionReadRepo(session).load_pool(
            profile_id=profile,
            user_id=user,
            source_ids=[sources["alpha"]],
            now=datetime.now(tz=UTC),
        )
    ).candidates
    assert [c.title for c in pool] == ["Upcoming event"]
