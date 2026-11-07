"""A duplicate cut that guarded nothing is released (ADR-0056).

The duplicate rule is enforced at selection, where the paper is not yet solved:
an item that holds a canonical URL another section already selected is cut
`duplicate_of` (docs/composition.md §2 step 4). That is the right place for the
*accounting* — a twin must not take a block slot and push a real story out.

But it can cut the only copy. When the section that registered the URL then sheds
the item for space, the twin that would have printed is already gone, and the
paper prints no copy at all: the reader is protected from a duplicate the paper
never had, and loses a story.

So the release runs after the solve, on the finished paper, and it is bounded:

1. find `duplicate_of` rows whose canonical URL the paper does not print;
2. offer that item to a block in its own section, respecting the block's cap;
3. solve **once**;
4. keep the new paper only when the released item prints **and** nothing that
   printed before stopped printing.

A refusal is not silent: the row's reason stops claiming a duplicate the paper
does not have.
"""

from __future__ import annotations

import dataclasses
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import Composed, ComposeService
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _paper

BIG = "harbour " * 250
SHARED = "https://example.com/shared"


async def _printed(session: AsyncSession, edition: uuid.UUID) -> list[tuple[str, str]]:
    rows = (
        await session.execute(
            text(
                "SELECT section_key, display FROM edition_items"
                " WHERE edition_id = :id ORDER BY page, row"
            ),
            {"id": edition},
        )
    ).mappings()
    return [(row["section_key"], row["display"]["facets"]["title"]) for row in rows]


async def _cuts(session: AsyncSession, edition: uuid.UUID) -> list[tuple[str, str, dict]]:
    rows = (
        await session.execute(
            text("SELECT section_key, reasons FROM edition_cuts WHERE edition_id = :id"),
            {"id": edition},
        )
    ).mappings()
    return [
        (row["section_key"], reason["code"], reason.get("params", {}))
        for row in rows
        for reason in row["reasons"]
    ]


async def _shed_twin_paper(
    session: AsyncSession, *, mid_max: int | None = None, mid_pages: int | None = None
) -> tuple[uuid.UUID, dict[str, uuid.UUID]]:
    """`early` sheds the URL's first holder; `mid` holds the twin that could print.

    `early` cannot start the tall story on the paper's first page, so the item
    that registered `SHARED` never prints. `mid` selected a different item id with
    the same URL and was cut `duplicate_of` — the case this module is about.
    """
    user = await make_user(session)
    mid: dict = {"key": "mid", "title": "Mid", "feed": {"aliases": ["alpha"]}}
    if mid_pages is not None:
        mid["pages"] = mid_pages
    if mid_max is not None:
        mid["blocks"] = [
            {"key": "one", "max": mid_max, "selection": {"feed": {"aliases": ["alpha"]}}}
        ]
    layout = {
        "schema": 3 if mid_max is not None else 1,
        "name": "Release",
        "sections": [
            {"key": "early", "title": "Early", "feed": {"aliases": ["beta"]}, "pages": 1},
            mid,
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    versions: dict[str, uuid.UUID] = {}
    for title, alias, minutes, url, body in (
        ("Twin", "beta", 5, SHARED, BIG),
        ("Filler", "beta", 6, "https://example.com/filler", None),
        ("Original", "alpha", 4, SHARED, None),
    ):
        _item, version = await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=title,
            title=title,
            url=url,
            published_at=NOW - timedelta(minutes=minutes),
            payload={"body": [{"kind": "paragraph", "text": body}]} if body else None,
        )
        versions[title] = version
    return profile, versions


async def test_a_duplicate_cut_is_released_when_no_copy_prints(session: AsyncSession) -> None:
    """The story prints instead of being cut for a duplicate that never happened."""
    profile, _versions = await _shed_twin_paper(session)

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert await _printed(session, edition) == [("early", "Filler"), ("mid", "Original")]
    # The released story is in the paper, so there is no duplicate row to explain.
    assert all(code != "duplicate_of" for _section, code, _params in await _cuts(session, edition))


def _facets(row: dict[str, object]) -> object:
    display = row.get("display")
    return display.get("facets") if isinstance(display, dict) else None


async def _titles_of(composed: Composed) -> list[str]:
    return [
        facets["title"]
        for row in composed.item_rows
        if isinstance(facets := _facets(row), dict) and isinstance(facets.get("title"), str)
    ]


def _solve_drops(monkeypatch: pytest.MonkeyPatch, dropped: set[uuid.UUID]) -> None:
    """Make the release pass's one solve behave as if `dropped` did not fit."""
    from app.composition import release as release_module

    real_solve = release_module.solve

    def solve_without(**kwargs: object) -> object:
        plan = real_solve(**kwargs)  # type: ignore[arg-type]
        return dataclasses.replace(
            plan,
            placements=tuple(p for p in plan.placements if p.item_version_id not in dropped),
        )

    monkeypatch.setattr(release_module, "solve", solve_without)


async def test_a_release_that_gains_nothing_is_refused(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The accept rule is "the story prints", measured from the solve.

    The solver is the only thing that knows whether the released item fits, so the
    pass asks it and checks. Here the solve is made to refuse the item: the paper
    must be kept as it was, with the duplicate row still explaining the absence.
    """
    profile, versions = await _shed_twin_paper(session)
    _solve_drops(monkeypatch, {versions["Original"]})

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert [title for _section, title in await _printed(session, edition)] == ["Filler"]
    assert ("mid", "duplicate_of", {"canonical_url": SHARED}) in await _cuts(session, edition)


async def test_a_release_that_displaces_a_printed_story_is_refused(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing that printed may leave to make room for the released story.

    The walk grows a section's pages rather than drop a story, so this case is
    hard to reach in a real paper — which is exactly why the rule is cheap
    insurance. Here the solver is made to drop a story that printed, and the pass
    must refuse: a paper that trades one story for another is not an improvement.
    """
    profile, versions = await _shed_twin_paper(session)
    _solve_drops(monkeypatch, {versions["Filler"]})

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert [title for _section, title in await _printed(session, edition)] == ["Filler"]
    assert ("mid", "duplicate_of", {"canonical_url": SHARED}) in await _cuts(session, edition)


async def test_a_full_block_refuses_the_release(session: AsyncSession) -> None:
    """An authored `max` is editorial capacity: a release may not exceed it.

    `mid`'s one block holds one item of its own (`Fresh`, from `gamma`), so the
    cap is spent. The twin is refused and its duplicate row stands: the reader is
    told the item was a second copy, which is true, and the block keeps the
    capacity its author reserved.
    """
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Capped",
        "sections": [
            {"key": "early", "title": "Early", "feed": {"aliases": ["beta"]}, "pages": 1},
            {
                "key": "mid",
                "title": "Mid",
                "feed": {"aliases": ["alpha", "gamma"]},
                "blocks": [
                    {"key": "one", "max": 1, "selection": {"feed": {"aliases": ["alpha", "gamma"]}}}
                ],
            },
        ],
    }
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha", "beta", "gamma"], layout=layout
    )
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
    await seed_item(
        session,
        user_id=user,
        source_id=sources["gamma"],
        external_id="Fresh",
        title="Fresh",
        url="https://example.com/fresh",
        published_at=NOW - timedelta(minutes=1),
    )

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    printed = [title for _section, title in await _printed(session, edition)]
    assert "Original" not in printed
    assert ("mid", "duplicate_of", {"canonical_url": SHARED}) in await _cuts(session, edition)


async def test_two_plans_with_a_release_are_identical(session: AsyncSession) -> None:
    """The release is deterministic: the preview and the scheduler agree."""
    profile, _versions = await _shed_twin_paper(session)
    service = ComposeService(session)

    first = await service.plan(profile, now=NOW, trigger="manual")
    second = await service.plan(profile, now=NOW, trigger="manual")

    def shape(composed: Composed) -> tuple[object, ...]:
        rows = composed.item_rows
        cuts = composed.cut_rows
        return (
            [(row["section_key"], row["item_version_id"]) for row in rows],
            [(row["section_key"], row["item_version_id"]) for row in cuts],
        )

    assert shape(first) == shape(second)
