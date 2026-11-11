"""A block's authored size bounds what it spends, and never adds a page (ADR-0044).

This file replaces three probes that characterised a bug instead of a rule. They
recompiled `place_tile` from its own source text, patched `walk.place_tile`, and
monkeypatched `blocks_for_section` to inject a `height` the shipped path dropped
— so they proved a compiled copy, not the composer. Both defects they were
working around are fixed, and this is the contract those probes were reaching
for:

1. **The size reaches the walk.** `blocks_for_section` used to build a `Block`
   without `height`, so every block printed "as needed" and the surface's Size
   control did nothing. That is the first test.
2. **A size is a cap.** "The first entry always prints" (ADR-0044 §3) is a rule
   for an empty block. Once a row has printed, the budget stops the block; it
   does not license one more row past the target.
3. **A size never adds a page** (ADR-0044 §4). A block that runs out of its
   share is cut for `height`; it does not continue on the next page.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.arrange import height_rows
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow

# A page's rows at the fixture's own leading, which is what a share divides.
ROWS = PageGeometry().rows_per_page(TypeSpec().leading_px)


def _layout(
    *, look: str, height: str | None, media: str | None = None, quiet_front: bool = False
) -> dict:
    block: dict[str, object] = {"key": "block", "look": look}
    if media:
        block["selection"] = {"media": media}
    if height:
        block["height"] = height
    sections: list[dict] = []
    if quiet_front:
        # The paper's opening block is pinned to the lead role, and a lead is a
        # story, which ignores a height by design (ADR-0044 §2). A front section
        # that matches nothing gives the block under test a non-opening place.
        sections.append(
            {
                "key": "front",
                "title": "Front",
                "pages": 1,
                "feed": {"tags": ["matches-nothing"]},
                "blocks": [{"key": "lead"}],
            }
        )
    sections.append(
        {
            "key": "watch",
            "title": "Watch",
            "pages": 4,
            "feed": {"aliases": ["alpha"]},
            "blocks": [block],
        }
    )
    return {"schema": 3, "name": "Height contract", "sections": sections}


async def _seed_videos(session: AsyncSession, *, user, source, count: int) -> None:
    for index in range(count):
        await seed_item(
            session,
            user_id=user,
            source_id=source,
            external_id=f"video-{index}",
            title=f"Video {index}",
            url=f"https://example.com/{index}",
            published_at=NOW - timedelta(minutes=index + 1),
            item_type="video",
        )


async def _printed(session: AsyncSession, *, edition, user) -> list[dict]:
    rows = await session.execute(
        text(
            "SELECT page, row, row_span FROM edition_items"
            " WHERE edition_id=:e AND user_id=:u ORDER BY page, row"
        ),
        {"e": edition, "u": user},
    )
    return [dict(row) for row in rows.mappings().all()]


async def _cut_reasons(session: AsyncSession, *, edition, user) -> list[str]:
    rows = await session.execute(
        text("SELECT reasons FROM edition_cuts WHERE edition_id=:e AND user_id=:u"),
        {"e": edition, "u": user},
    )
    # `reasons` is one stored row per cut, holding a list of `{kind, code, params}`.
    return [
        reason["params"].get("reason")
        for (reasons,) in rows.all()
        for reason in reasons
        if isinstance(reason.get("params"), dict) and "reason" in reason["params"]
    ]


async def test_a_block_size_reaches_the_walk(session: AsyncSession) -> None:
    """The regression: the size used to be dropped before the walk saw it."""
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha"],
        layout=_layout(look="tile", height="quarter", media="video"),
    )
    await _seed_videos(session, user=user, source=sources["alpha"], count=12)

    edition = await _compose(session, profile)
    printed = await _printed(session, edition=edition, user=user)
    assert 0 < len(printed) < 12
    assert await _cut_reasons(session, edition=edition, user=user) == ["height"] * (
        12 - len(printed)
    )


async def test_a_block_without_a_size_prints_what_fits_the_pages(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha"],
        layout=_layout(look="tile", height=None, media="video"),
    )
    await _seed_videos(session, user=user, source=sources["alpha"], count=12)

    edition = await _compose(session, profile)

    assert len(await _printed(session, edition=edition, user=user)) == 12
    assert await _cut_reasons(session, edition=edition, user=user) == []


async def test_a_grid_never_spends_more_than_its_share(session: AsyncSession) -> None:
    """One tile row always prints; a second row past the target does not."""
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha"],
        layout=_layout(look="tile", height="quarter", media="video"),
    )
    await _seed_videos(session, user=user, source=sources["alpha"], count=12)

    edition = await _compose(session, profile)
    printed = await _printed(session, edition=edition, user=user)

    budget = height_rows("quarter", ROWS)
    assert budget is not None
    # The block's own extent, measured from its first row: the grid rows are the
    # page's, and the block starts below the sheet's header.
    start = min(row["row"] for row in printed)
    spent = max(row["row"] + row["row_span"] for row in printed) - start
    # The block's own rows stay inside the share, or one row if that row alone
    # is taller than the share — never a second row on top of it.
    tile_rows = printed[0]["row_span"]
    assert spent <= budget or spent == tile_rows


async def test_a_size_never_adds_a_page(session: AsyncSession) -> None:
    """ADR-0044 §4: the budget is a cap, so the grid does not spill over."""
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha"],
        layout=_layout(look="tile", height="page", media="video"),
    )
    await _seed_videos(session, user=user, source=sources["alpha"], count=30)

    edition = await _compose(session, profile)
    printed = await _printed(session, edition=edition, user=user)

    assert {row["page"] for row in printed} == {"A1"}
    assert 0 < len(printed) < 30
    assert await _cut_reasons(session, edition=edition, user=user) == ["height"] * (
        30 - len(printed)
    )


async def test_an_entry_block_spends_its_share_on_whole_entries(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha"],
        layout=_layout(look="line", height="quarter", quiet_front=True),
    )
    for index in range(12):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"story-{index}",
            title=f"Story {index}",
            url=f"https://example.com/story-{index}",
            published_at=NOW - timedelta(minutes=index + 1),
        )

    edition = await _compose(session, profile)
    printed = await _printed(session, edition=edition, user=user)

    assert 0 < len(printed) < 12
    assert await _cut_reasons(session, edition=edition, user=user) == ["height"] * (
        12 - len(printed)
    )
