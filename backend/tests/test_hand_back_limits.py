"""The two limits the hand-back may not cross, and the promise that it repeats.

Settled contract (owner, 2026-11-08):

1. **The page ceiling holds.** A hand-back that would push the paper past
   `EDITION_PAGES_MAX` is refused: the paper keeps the plan it printed, and the
   shed item stays unseen so a later edition tries again (ADR-0052 rule 3).
2. **One canonical URL, one copy.** Two item ids that carry the same
   canonical URL never both print. The guard sits in selection, not in the
   hand-back: a section *selects* an item before the walk places it, and the
   edition-wide URL set is written at selection, so a shed item still holds its
   URL against every later section. The cost of that order is pinned below
   (a shed twin can suppress the copy that would have printed) and is reported
   for its own decision, because moving the guard to the walk is a composition
   seam change (ADR-0052 rule 1).
3. **The decisions repeat.** Two plans from the same reads, the same clock and
   the same layout are identical — including the hand-back's extra solve.
   Recovery that depended on a set iteration order would make the reader's
   preview disagree with the scheduler's paper.

All three run against the service, so the guards are exercised where they are
reached in life: at compose time, with real rows behind them.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.errors import EditionPageLimitError
from app.services.compose import Composed, ComposeService
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _paper

BIG = "harbour " * 250
SHARED = "https://example.com/shared"


async def _printed(session: AsyncSession, edition: uuid.UUID, user_id: uuid.UUID) -> list:
    """(section key, title) for what the stored edition prints, in reading order."""
    rows = (
        await session.execute(
            text(
                "SELECT section_key, display FROM edition_items"
                " WHERE edition_id = :id AND user_id = :u ORDER BY section_key, row"
            ),
            {"id": edition, "u": user_id},
        )
    ).mappings()
    return [(row["section_key"], row["display"]["facets"]["title"]) for row in rows]


async def _cuts(
    session: AsyncSession, edition: uuid.UUID, user_id: uuid.UUID
) -> list[tuple[str, str, str | None]]:
    rows = (
        await session.execute(
            text(
                "SELECT section_key, reasons FROM edition_cuts"
                " WHERE edition_id = :id AND user_id = :u"
            ),
            {"id": edition, "u": user_id},
        )
    ).mappings()
    return [
        (row["section_key"], reason["code"], reason.get("params", {}).get("reason"))
        for row in rows
        for reason in row["reasons"]
    ]


def _shed_paper(later_aliases: list[str]) -> dict:
    """A front page that cannot print both stories, and a section that can.

    The tall `alpha` story loses the front page to the short `beta` one, which is
    the shape the hand-back exists for.
    """
    return {
        "schema": 1,
        "name": "Hand back",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha", "beta"]}, "pages": 1},
            {
                "key": "later",
                "title": "Later",
                "feed": {"aliases": later_aliases},
            },
        ],
    }


async def _seed_shed_paper(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID]:
    """Seed the shed paper. Returns (profile id, the tall story's item id)."""
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha", "beta"], layout=_shed_paper(["alpha"])
    )
    big_id, _ = await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="Big",
        title="Big",
        url="https://example.com/big",
        published_at=NOW - timedelta(minutes=5),
        payload={"body": [{"kind": "paragraph", "text": BIG}]},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="Small",
        title="Small",
        url="https://example.com/small",
        published_at=NOW - timedelta(minutes=6),
    )
    return profile, big_id


async def _seen(session: AsyncSession, profile: uuid.UUID, user_id: uuid.UUID) -> set[uuid.UUID]:
    rows = (
        await session.execute(
            text("SELECT item_id FROM profile_item_seen WHERE profile_id = :p AND user_id = :u"),
            {"p": profile, "u": user_id},
        )
    ).mappings()
    return {row["item_id"] for row in rows}


# --- 1. the page ceiling ----------------------------------------------------


async def test_a_hand_back_that_would_break_the_ceiling_is_refused(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The catch is real, and what it catches leaves the printed paper alone.

    A real ceiling needs twenty-four real pages under the real geometry, which is
    both slow and brittle to seed. So the *trigger* is simulated: the solve the
    hand-back adds — `app.composition.recovery.solve` — raises
    `EditionPageLimitError`, exactly as `_require_complete` does when the added
    item finds no page. The paper's own solve is the real solver, so the paper
    that must survive is genuine, and the assertions are about outcomes: what
    prints, what is cut, what is unseen.
    """
    from app.composition import recovery as recovery_module

    solves: list[int] = []

    def ceiling_on_the_hand_back(*args: object, **kwargs: object) -> object:
        solves.append(len(solves) + 1)
        raise EditionPageLimitError()

    monkeypatch.setattr(recovery_module, "solve", ceiling_on_the_hand_back)
    profile, big_id = await _seed_shed_paper(session)
    user_id = await session.scalar(
        text("SELECT user_id FROM profiles WHERE id = :p"), {"p": profile}
    )

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert solves == [1], "the hand-back must have tried its one extra solve"
    # The paper it had is the paper it keeps: the tall story does not appear.
    assert await _printed(session, edition, user_id) == [("front", "Small")]
    # And the cut still says what really happened, attributed to the front page.
    assert ("front", "cut_moved_for_space", "front_page") in await _cuts(session, edition, user_id)
    # Rule 3: an item that never printed stays unseen, so tomorrow tries again.
    assert big_id not in await _seen(session, profile, user_id)


# --- 2. one canonical URL, one copy ----------------------------------------

TWIN_LAYOUT: dict = {
    "schema": 1,
    "name": "Twin",
    "sections": [
        {"key": "early", "title": "Early", "feed": {"aliases": ["beta"]}, "pages": 1},
        {"key": "mid", "title": "Mid", "feed": {"aliases": ["alpha"]}},
        {"key": "end", "title": "End", "feed": {"aliases": ["beta"]}},
    ],
}


async def _twins(session: AsyncSession, *, receiver: bool) -> tuple[uuid.UUID, uuid.UUID]:
    """The tall `beta` story shed on the front page, and its `alpha` twin.

    The shed story is the newest of its source, so it reaches the paper's first
    page first and cannot start there: that is the space cut the hand-back may
    release. `mid` holds a different item id with the **same canonical URL**,
    and `end` takes `beta` back — so if nothing stops it, the URL prints twice.
    """
    user = await make_user(session)
    layout = {**TWIN_LAYOUT}
    if not receiver:
        # No section after `mid` can reach the shed story, so it can never be
        # recovered; the twin in `mid` is the only copy that could print.
        layout["sections"] = [
            *TWIN_LAYOUT["sections"][:2],
            {"key": "end", "title": "End", "feed": {"aliases": ["gamma"]}},
        ]
    aliases = ["alpha", "beta"] if receiver else ["alpha", "beta", "gamma"]
    profile, sources = await _paper(session, user_id=user, aliases=aliases, layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="Twin",
        title="Twin",
        url=SHARED,
        published_at=NOW - timedelta(minutes=5),
        payload={"body": [{"kind": "paragraph", "text": BIG}]},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="Filler",
        title="Filler",
        url="https://example.com/filler",
        published_at=NOW - timedelta(minutes=6),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="Original",
        title="Original",
        url=SHARED,
        published_at=NOW - timedelta(minutes=4),
    )
    return profile, user


async def _printed_urls(session: AsyncSession, edition: uuid.UUID) -> list[str]:
    """The canonical URL of every row the edition prints, in reading order."""
    rows = (
        await session.execute(
            text(
                "SELECT v.canonical_url FROM edition_items e"
                " JOIN item_versions v ON v.id = e.item_version_id"
                " WHERE e.edition_id = :id ORDER BY e.section_key, e.row"
            ),
            {"id": edition},
        )
    ).scalars()
    return list(rows)


async def test_one_canonical_url_prints_once(session: AsyncSession) -> None:
    """A shed story and a live twin share one URL: the paper prints one copy.

    Both copies are in play here — `early` sheds the tall `beta` story for space
    and `end` would take it back — so this is the case where a hand-back could
    have printed a second copy of a URL the paper already carries.
    """
    profile, user = await _twins(session, receiver=True)

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert (await _printed_urls(session, edition)).count(SHARED) <= 1
    # The reader learns why a copy is absent instead of the row vanishing.
    cuts = await _cuts(session, edition, user)
    assert any(code == "duplicate_of" for _section, code, _reason in cuts)


async def test_a_shed_twin_can_suppress_the_copy_that_would_have_printed(
    session: AsyncSession,
) -> None:
    """Known cost of guarding at selection instead of at placement.

    `early` sheds the tall `beta` story, and nothing after `mid` can reach it, so
    it never prints. Its URL was nevertheless written to the edition-wide set
    when `early` selected it, so `mid`'s live copy is cut as `duplicate_of` — and
    the paper prints no copy at all. The duplicate rule then protects a reader
    from nothing while costing that reader a story.

    This test pins the behaviour that exists, not the behaviour we want: the fix
    is to enforce "one URL, one placement" where the placement happens (the
    walk), which is a composition seam change with its own ADR. If that lands,
    this test flips and its name is the specification.
    """
    profile, user = await _twins(session, receiver=False)

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert SHARED not in await _printed_urls(session, edition)
    assert ("mid", "duplicate_of", None) in await _cuts(session, edition, user)


# --- 3. the decisions repeat ------------------------------------------------


def _decisions(composed: Composed) -> tuple[object, ...]:
    """Everything a plan decided, with the per-run edition id removed."""

    def rows(items: list[dict[str, object]]) -> tuple[dict[str, object], ...]:
        # `edition_id` and `first_edition_id` are this run's fresh uuid4, not a
        # decision: the same reads in a new run would name a different edition.
        return tuple(
            {k: v for k, v in row.items() if k not in {"edition_id", "first_edition_id"}}
            for row in items
        )

    return (
        composed.number,
        composed.local_date,
        composed.page_count,
        rows(composed.item_rows),
        rows(composed.cut_rows),
        rows(composed.seen_rows),
        composed.notes,
        composed.fill,
        composed.window_cuts,
        composed.seen_cuts,
        dict(composed.frozen_layout),
    )


def _titles(rows: list[dict[str, object]]) -> list[str]:
    """The headline each printed row draws, in the order the rows are stored."""
    found: list[str] = []
    for row in rows:
        display = row.get("display")
        facets = display.get("facets") if isinstance(display, dict) else None
        title = facets.get("title") if isinstance(facets, dict) else None
        if isinstance(title, str):
            found.append(title)
    return found


async def test_two_plans_from_the_same_reads_are_identical(session: AsyncSession) -> None:
    """With a hand-back in play, two plans agree to the row.

    The hand-back adds a solve and an insertion point, both of which depend on
    iteration order. The preview calls `plan()`; the scheduler calls `compose()`.
    If those two disagreed, the reader would be shown a paper nobody prints.
    """
    profile, _big_id = await _seed_shed_paper(session)
    service = ComposeService(session)

    first = await service.plan(profile, now=NOW, trigger="manual")
    second = await service.plan(profile, now=NOW, trigger="manual")

    # The recovery really is in the paper this test is comparing.
    assert _titles(first.item_rows).count("Big") == 1
    assert _decisions(first) == _decisions(second)
