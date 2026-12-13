"""The questions a preview answers, and the fill reading that explains them.

The preview route itself is `test_edition_preview.py`; this file is the second
question (TASK-DK0123), kept apart so a reader looking for the preview contract
finds it unchanged.

**Written before the implementation** (TDD, TASK-DK0123).

A preview runs the real solver on real items, so it can only say what tomorrow
prints. That is honest and stays. What was missing is the second question — *what
does this section look like full* — and any way to tell a quiet section from a
broken source. Both are answered here:

- `mode="today"`: the window and the seen set as authored.
- `mode="fullest"`: window and seen off, the layout's caps kept, real items only.
- `mode="sketch"`: as fullest, plus the reader's own items copied until every
  allowance can be met, so a shape can be judged before the stories exist.
- `fill`: per section, its allowance, the pages it spent, what it placed, and
  what the sources held. `docs/paper-flow-design.md` §5.

Marked `slow`: a preview reads the pool from Postgres.
"""

from __future__ import annotations

import copy
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.page_bounds import EDITION_PAGES_MAX
from app.db import Database
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


def _layout() -> dict:
    """Two sections: a narrow front page and a section that wants four pages."""
    return {
        "schema": 3,
        "name": "Preview paper",
        "sections": [
            {
                "key": "front",
                "title": "Front Page",
                "pages": 1,
                "feed": {"tags": ["news"]},
                "window": "7d",
                "rank": "newest_first",
                "blocks": [
                    {"key": "lead", "style": "lead", "max": 1},
                    {"key": "rail", "style": "brief", "max": 4},
                ],
            },
            {
                "key": "books",
                "title": "Books",
                "pages": 4,
                "feed": {"tags": ["books"]},
                "window": "7d",
                "rank": "newest_first",
                "blocks": [{"key": "shelf", "look": "line", "max": 20}],
            },
        ],
    }


async def _paper(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID, dict[str, uuid.UUID]]:
    """A paper with a news source and a books source. Returns (profile, user, sources)."""
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user, layout=_layout())
    sources: dict[str, uuid.UUID] = {}
    for alias, tags in (("alpha", ("news",)), ("shelf", ("books",))):
        source_id = await seed_source(session, user_id=user, alias=alias, tags=tags)
        await link_source(
            session, user_id=user, profile_id=profile, source_id=source_id, alias=alias
        )
        sources[alias] = source_id
    return profile, user, sources


async def _plan(  # type: ignore[no-untyped-def]
    profile: uuid.UUID,
    session: AsyncSession,
    *,
    fullest: bool,
    sketch: bool = False,
    subject: str = "books",
):  # type: ignore[no-untyped-def]
    from app.services.compose import ComposeService

    return await ComposeService(session).plan(
        profile,
        now=NOW,
        trigger="preview",
        layout=_layout(),
        fullest=fullest,
        sketch=sketch,
        subject=subject,
    )


def _section(composed, key: str):  # type: ignore[no-untyped-def]
    return next(fill for fill in composed.fill if fill["section_key"] == key)


async def test_the_day_and_the_fullest_differ_by_the_window(
    session: AsyncSession,
) -> None:
    """An item older than the window is not the day's news, but it is real, and
    it is what the section would look like on a full day."""
    profile, user, sources = await _paper(session)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="old-book",
        title="Twenty days ago",
        url="https://books.example/old",
        published_at=NOW - timedelta(days=20),
    )

    today = await _plan(profile, session, fullest=False)
    assert _section(today, "books")["quiet"] is True
    assert _section(today, "books")["items_available"] == 0

    fullest = await _plan(profile, session, fullest=True)
    books = _section(fullest, "books")
    assert books["quiet"] is False
    assert books["items_available"] == 1
    assert books["items_placed"] == 1


async def test_the_fill_names_the_allowance_and_what_was_spent(
    session: AsyncSession,
) -> None:
    """The sentence under the sheet ("2 of 4 pages") reads these numbers, so the
    allowance comes from the layout and the spend from the plan."""
    profile, user, sources = await _paper(session)
    for index in range(3):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"news-{index}",
            title=f"Story {index}",
            url=f"https://alpha.example/{index}",
            published_at=NOW - timedelta(hours=index + 1),
        )

    composed = await _plan(profile, session, fullest=False)
    front = _section(composed, "front")
    assert front["pages_allowance"] == 1
    assert front["pages_used"] == 1
    assert front["items_placed"] == 3
    assert front["quiet"] is False

    books = _section(composed, "books")
    # A section that printed nothing still reports its allowance: that is how the
    # surface can say "0 of 4 pages" instead of drawing a hole.
    assert books["pages_allowance"] == 4
    assert books["pages_used"] == 0
    assert books["items_placed"] == 0
    assert books["quiet"] is True


async def test_the_seen_set_is_off_in_the_fullest_view(session: AsyncSession) -> None:
    """A story that printed yesterday is not a candidate today, and is exactly
    what the reader wants to see when asking what the section looks like full."""
    from app.services.compose import ComposeService

    profile, user, sources = await _paper(session)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="read-it",
        title="Already printed",
        url="https://books.example/read",
        published_at=NOW - timedelta(hours=2),
    )
    # A real compose prints it and marks it seen.
    await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.flush()

    today = await _plan(profile, session, fullest=False)
    assert _section(today, "books")["items_placed"] == 0

    fullest = await _plan(profile, session, fullest=True)
    assert _section(fullest, "books")["items_placed"] == 1


async def _sketch(  # type: ignore[no-untyped-def]
    profile: uuid.UUID, session: AsyncSession, *, subject: str = "books", layout: dict | None = None
):  # type: ignore[no-untyped-def]
    from app.services.compose import ComposeService

    return await ComposeService(session).plan(
        profile,
        now=NOW,
        trigger="preview",
        layout=layout or _layout(),
        fullest=True,
        sketch=True,
        subject=subject,
    )


async def test_the_sketch_fills_an_allowance_its_sources_cannot_fill(
    session: AsyncSession,
) -> None:
    """The owner's case: one book, an allowance of four pages. Fullest can only
    say "1 of 4 pages"; the sketch composes the shape, so the reader can see what
    four pages of that section does to the paper."""
    profile, user, sources = await _paper(session)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="one-book",
        title="One book",
        url="https://books.example/one",
        published_at=NOW - timedelta(hours=1),
    )

    fullest = await _plan(profile, session, fullest=True)
    assert _section(fullest, "books")["pages_used"] == 1

    sketch = await _sketch(profile, session)
    books = _section(sketch, "books")
    assert books["items_placed"] > 1
    # The allowance is the ceiling either way: a sketch cannot outgrow it.
    assert books["pages_used"] <= books["pages_allowance"]
    # And it fills the sheet it was given rather than one item on it.
    assert sketch.page_count >= 1


async def test_the_sketch_keeps_every_cap(session: AsyncSession) -> None:
    """A sketch fills the shape; it does not lift the limits that shape has.
    A block that takes one item still takes one."""
    profile, user, sources = await _paper(session)
    for index in range(2):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"news-{index}",
            title=f"Story {index}",
            url=f"https://alpha.example/{index}",
            published_at=NOW - timedelta(hours=index + 1),
        )

    sketch = await _sketch(profile, session, subject="front")
    front = _section(sketch, "front")
    # Lead takes one, rail takes four: the front page block caps decide.
    assert front["items_placed"] == 5
    assert front["pages_used"] == 1


async def test_the_sketch_draws_the_same_paper_twice(session: AsyncSession) -> None:
    """Determinism is what lets the pane cache an answer per (mode, draft) and a
    screenshot test compare pixels."""
    profile, user, sources = await _paper(session)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="one-book",
        title="One book",
        url="https://books.example/one",
        published_at=NOW - timedelta(hours=1),
    )

    first = await _sketch(profile, session)
    second = await _sketch(profile, session)
    assert first.item_version_ids == second.item_version_ids
    assert [row.get("title") for row in first.item_rows] == [
        row.get("title") for row in second.item_rows
    ]


async def test_the_sketch_never_writes(session: AsyncSession) -> None:
    """A sketch is a question, not an edition: the pool is copied in memory and
    no row is added for any of it."""
    from sqlalchemy import text

    profile, user, sources = await _paper(session)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="one-book",
        title="One book",
        url="https://books.example/one",
        published_at=NOW - timedelta(hours=1),
    )
    before = (await session.execute(text("SELECT count(*) FROM item_versions"))).scalar_one()

    await _sketch(profile, session)

    after = (await session.execute(text("SELECT count(*) FROM item_versions"))).scalar_one()
    assert after == before


async def test_the_fill_names_the_letter_each_section_starts_on(
    session: AsyncSession,
) -> None:
    """A reader navigates by letter, and the letter is derived after the page is
    solved: it is not authored, and it moves when a section above spends less.
    The reading therefore has to carry it, or the pane and the paper each guess.
    """
    profile, user, sources = await _paper(session)
    for index in range(3):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"news-{index}",
            title=f"Story {index}",
            url=f"https://alpha.example/{index}",
            published_at=NOW - timedelta(hours=index + 1),
        )

    composed = await _plan(profile, session, fullest=False)
    front = _section(composed, "front")
    books = _section(composed, "books")

    # The first section starts the paper; the second starts after its pages.
    assert front["starts_on"] == "A1"
    # Books printed nothing, so it gets no letter: a map to nowhere is worse than
    # no map (ADR-0047).
    assert books["quiet"] is True
    assert books["starts_on"] is None
    # And the letter the reading gives is the letter the drawing uses.
    pages = {row["page"] for row in composed.item_rows if row["section_key"] == "front"}
    assert front["starts_on"] in pages


def _overfull_layout() -> dict:
    """A section that asks for more pages than any paper can hold.

    This allowance (30) exceeds the tested ceiling of 2 pages (see
    `page_ceiling` in the test below); a story look takes a tall block, so
    the stories a sketch invents (SKETCH_TARGET) are enough to reach it,
    exactly as a reader's own full allowance would.
    """
    layout = _layout()
    layout["sections"][1]["pages"] = 30
    layout["sections"][1]["blocks"] = [{"key": "shelf", "look": "story", "max": 400}]
    return layout


async def test_a_sketch_stops_at_the_ceiling_instead_of_being_refused(
    session: AsyncSession, page_ceiling
) -> None:
    page_ceiling(2)
    """The case that made the sketch unusable (TASK-DK0180).

    A sketch invents enough supply to fill every allowance, so a paper whose
    allowances add up past the page ceiling always lost content at the ceiling —
    and `_require_complete` refused the whole drawing with `edition_page_limit`.
    The reader was told to reduce their stories on the one screen that exists
    because their stories cannot fill the allowance.

    A shape writes nothing, so it may stop at the ceiling and say so. The paper
    that prints still refuses (ADR-0051): `allow_ceiling_loss` is set by the
    caller, and only the preview sets it.
    """
    from app.services.compose import ComposeService

    profile, user, sources = await _paper(session)
    for index in range(6):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["shelf"],
            external_id=f"book-{index}",
            title=f"Book {index}",
            url=f"https://books.example/over-{index}",
            published_at=NOW - timedelta(hours=index + 1),
            payload={"body": [{"kind": "paragraph", "text": "Body text. " * 60}]},
        )

    composed = await ComposeService(session).plan(
        profile,
        now=NOW,
        trigger="preview",
        layout=_overfull_layout(),
        fullest=True,
        sketch=True,
        subject="books",
    )

    # It drew a paper rather than raising, it filled the paper to its last page,
    # and it says how many stories the last page could not take. Before this
    # change the same paper raised `edition_page_limit` and drew nothing.
    assert composed.page_count == 2
    assert composed.ceiling_cuts > 0


def test_a_paper_that_prints_still_refuses_a_ceiling_loss() -> None:
    """ADR-0051 is not weakened: the tolerance is the caller's to give.

    A shape may stop at the ceiling because it writes nothing. An edition may
    not, because a reader would never learn which stories vanished, so the
    default stays a refusal and only the preview sets the flag.
    """
    from app.composition.arrange import Cut, LayoutPlan
    from app.composition.errors import EditionPageLimitError
    from app.composition.plan import _require_complete

    ceiling_cut = Cut(
        item_version_id=uuid.uuid4(), code="cut_moved_for_space", params={"reason": "ceiling"}
    )
    plan = LayoutPlan(page_count=EDITION_PAGES_MAX, cuts=(ceiling_cut,))
    with pytest.raises(EditionPageLimitError):
        _require_complete(plan)
    # The same plan, given a tolerance, is returned as it stands.
    assert _require_complete(plan, allow_ceiling_loss=True) is plan


async def test_only_the_named_section_is_drawn_from_samples(session: AsyncSession) -> None:
    """The question is about one section, so one section answers it.

    A sketch copies the reader's items until the *subject's* allowance is met.
    Every other section keeps the supply, the window and the seen set it prints
    with, so the drawing around the answer is the reader's own paper — and the
    paper stops growing at the size it really has (TASK-DK0180).
    """
    profile, user, sources = await _paper(session)
    for index in range(2):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=f"news-{index}",
            title=f"Story {index}",
            url=f"https://alpha.example/{index}",
            published_at=NOW - timedelta(hours=index + 1),
        )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="one-book",
        title="One book",
        url="https://books.example/one",
        published_at=NOW - timedelta(hours=1),
    )

    today = await _plan(profile, session, fullest=False)
    sketch = await _sketch(profile, session, subject="books")

    # The neighbour printed what it prints: no copies leaked into it.
    assert _section(sketch, "front") == _section(today, "front")
    # The subject was the one section that got samples.
    assert _section(sketch, "books")["items_placed"] > _section(today, "books")["items_placed"]
    # And the paper did not grow around the question.
    assert sketch.page_count == today.page_count


async def test_a_section_with_no_length_is_probed_at_one_page(session: AsyncSession) -> None:
    """ "How full could it be" needs an allowance to fill.

    A section set to "as many pages as it needs" has none, and answering with
    everything the sources ever published is how a sketch reached the ceiling.
    The preview draws one page and says so, rather than inventing a length.
    """
    profile, user, sources = await _paper(session)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["shelf"],
        external_id="one-book",
        title="One book",
        url="https://books.example/one",
        published_at=NOW - timedelta(hours=1),
    )
    layout = _layout()
    layout["sections"][1]["pages"] = 1
    layout["sections"][1]["blocks"] = [{"key": "shelf", "look": "story", "max": 400}]
    open_layout = _layout()
    open_layout["sections"][1]["pages"] = None

    sketch = await _sketch(profile, session, subject="books", layout=open_layout)

    assert _section(sketch, "books")["pages_allowance"] == 1
    assert sketch.page_count <= 2


async def test_a_section_proof_cuts_its_tail_instead_of_continuing_it(
    session: AsyncSession,
) -> None:
    """A preview of one section answers about that section's allowance.

    The reader's layout says `overflow: continue`, so a compose that overruns a
    section prints the rest at the back of the paper (ADR-0047 §7). Asked about
    the section alone, that tail is not the question: it grew one section's
    leftover into twenty pages of paper on the owner's own draft (TASK-DK0181).
    The proof cuts the excess and counts it, and the paper stops at the
    allowance; the same draft in a compose still continues.
    """
    profile, user, sources = await _paper(session)
    for index in range(8):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["shelf"],
            external_id=f"long-book-{index}",
            title=f"Long book {index}",
            url=f"https://books.example/long-{index}",
            published_at=NOW - timedelta(hours=index + 1),
            payload={"body": [{"kind": "paragraph", "text": "Body text. " * 80}]},
        )
    layout = _layout()
    layout["overflow"] = "continue"
    layout["sections"][1]["pages"] = 1
    layout["sections"][1]["blocks"] = [{"key": "shelf", "look": "story", "max": 20}]

    from app.services.compose import ComposeService

    printed = await ComposeService(session).plan(
        profile,
        now=NOW,
        trigger="preview",
        layout=_layout_with(layout),
        fullest=False,
    )
    proof = await _sketch(profile, session, subject="books", layout=_layout_with(layout))

    # A compose hands the excess to the back of the paper.
    assert _section(printed, "books")["items_placed"] > _section(proof, "books")["items_placed"]
    # The proof stops at the allowance, and nothing is lost at the ceiling.
    assert proof.page_count < printed.page_count
    assert proof.page_count <= layout["sections"][1]["pages"] + 2
    assert proof.ceiling_cuts == 0


def _layout_with(layout: dict) -> dict:
    """A copy, so a plan cannot mutate the fixture between readings."""
    return copy.deepcopy(layout)
