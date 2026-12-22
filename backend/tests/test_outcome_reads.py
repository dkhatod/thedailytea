"""The outcome record and the read over it (ADR-0096 §3c, phase 5).

Two statements proved against a real database, neither of which commits: the session fixture
rolls back, so the module needs no sweep.

- **One open is one row.** `mark_read` is the only producer the product has, and §7.3's measure
  is a row count: a second row per open inflates it exactly the way a missing writer deflates it.
- **The read names the feature, its desk and its weight.** `outcomes` joins `item_reads` to
  the edition's frozen `composition_plan`; an unopened feature is reported as unopened.

The editions here are inserted rows, not composes: the read is about what a stored plan says, so
the plan is the fixture. `test_reads.py` owns the route-level contract (idempotent, 404 for
another reader's edition); this file owns the table and the measure.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from json import dumps

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.probes.outcomes import read as read_outcomes
from app.services.reads import mark_read
from tests.compose_fixtures import seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 22, 6, 0, tzinfo=UTC)
#: A reason the schema accepts: the row states why the item is there.
REASON = [{"kind": "signal", "code": "test.why", "params": {}}]


async def _stored(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    features: tuple[tuple[int, str], ...] | None = None,
) -> tuple[uuid.UUID, list[uuid.UUID]]:
    """One stored edition printing one item per `(weight, desk)` in `features`.

    `features=None` stores an edition with one printed item and an empty plan: the writer test
    needs a row to mark, not a plan to read.
    """
    rows = features if features is not None else ((0, ""),)
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    printed: list[uuid.UUID] = []
    versions: list[uuid.UUID] = []
    for index, _ in enumerate(rows):
        item_id, version_id = await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"outcome-{index}",
            title=f"Story {index}",
            url=f"https://a.example/{index}",
            published_at=NOW,
        )
        printed.append(item_id)
        versions.append(version_id)
    plan = None
    if features is not None:
        desks: dict[str, list[str]] = {}
        for (_, desk), item_id in zip(rows, printed, strict=True):
            desks.setdefault(desk, []).append(str(item_id))
        plan = {
            "editorial": {
                "features": [
                    {"item_id": str(item_id), "weight": weight}
                    for (weight, _), item_id in zip(rows, printed, strict=True)
                ],
                "desks": [{"desk_id": desk, "features": ids} for desk, ids in desks.items()],
            }
        }
    edition_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count, user_id)"
            " VALUES (:e, :p, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " CAST(:plan AS jsonb), 'curated/5', 13, 'page-plan/13', '{}'::jsonb, 1, :u)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "d": NOW.date(),
            "now": NOW,
            "plan": dumps(plan) if plan is not None else "{}",
            "u": user_id,
        },
    )
    for position, version_id in enumerate(versions):
        await session.execute(
            text(
                "INSERT INTO edition_items (edition_id, rundown_group, position, item_version_id,"
                " reasons, user_id) VALUES (:e, 'read', :pos, :v, CAST(:reasons AS jsonb), :u)"
            ),
            {
                "e": edition_id,
                "pos": position,
                "v": version_id,
                "reasons": dumps(REASON),
                "u": user_id,
            },
        )
    await session.flush()
    return edition_id, printed


async def _row_count(session: AsyncSession, user_id: uuid.UUID) -> int:
    count = await session.execute(
        text("SELECT count(*) FROM item_reads WHERE user_id = :u"), {"u": user_id}
    )
    return count.scalar_one()


async def test_one_open_writes_exactly_one_row_and_a_repeat_writes_none(
    session: AsyncSession,
) -> None:
    user_id = await make_user(session)
    edition_id, printed = await _stored(session, user_id=user_id)

    assert await mark_read(session, user_id=user_id, edition_id=edition_id, item_id=printed[0])
    assert await _row_count(session, user_id) == 1
    held = await session.execute(
        text("SELECT edition_id, item_id FROM item_reads WHERE user_id = :u"), {"u": user_id}
    )
    assert held.all() == [(edition_id, printed[0])]

    # The same open again: the paper has one record of it, not two.
    assert await mark_read(session, user_id=user_id, edition_id=edition_id, item_id=printed[0])
    assert await _row_count(session, user_id) == 1


async def test_the_outcome_read_names_the_opened_feature_with_its_desk_and_weight(
    session: AsyncSession,
) -> None:
    user_id = await make_user(session)
    edition_id, printed = await _stored(
        session, user_id=user_id, features=((7, "read"), (2, "watch"))
    )
    opened_item = printed[0]
    await session.execute(
        # `read_at` is stated because the widened record has no default for it: a row exists
        # because of an act, and an open states its own time (ADR-0096 amendment 1 §3.2).
        text(
            "INSERT INTO item_reads (user_id, edition_id, item_id, read_at)"
            " VALUES (:u, :e, :i, now())"
        ),
        {"u": user_id, "e": edition_id, "i": opened_item},
    )
    await session.flush()

    outcomes = await session.run_sync(
        lambda sync: read_outcomes(sync.connection(), user_id=user_id, editions=1)
    )

    assert len(outcomes) == 1
    assert [(f.item_id, f.desk, f.weight, f.opened) for f in outcomes[0].features] == [
        (str(opened_item), "read", 7, True),
        (str(printed[1]), "watch", 2, False),
    ]
    assert outcomes[0].opened == 1


async def test_a_page_pass_is_not_an_open_in_the_measure(session: AsyncSession) -> None:
    """A row exists because the page was seen unopened; §7.3 measures opens, so it counts none.

    The widened record makes this row possible (ADR-0096 amendment 1 §2 signal "page seen"), and
    the measure is the thing the paper checks a model against: a pass that read as an open would
    overstate the one number the owner asked for.
    """
    user_id = await make_user(session)
    edition_id, printed = await _stored(
        session, user_id=user_id, features=((7, "read"), (2, "watch"))
    )
    await session.execute(
        text(
            "INSERT INTO item_reads (user_id, edition_id, item_id, seen_at)"
            " VALUES (:u, :e, :i, now())"
        ),
        {"u": user_id, "e": edition_id, "i": printed[0]},
    )
    await session.flush()
    outcomes = await session.run_sync(
        lambda sync: read_outcomes(sync.connection(), user_id=user_id, editions=1)
    )
    assert [(f.item_id, f.opened) for f in outcomes[0].features] == [
        (str(printed[0]), False),
        (str(printed[1]), False),
    ]
    assert outcomes[0].opened == 0
