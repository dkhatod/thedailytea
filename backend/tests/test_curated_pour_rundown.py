"""The rundown's rows: one block, one column, and what a short page takes from it.

`test_curated_pour.py` owns the pour's page rules; these pin the one section that states
groups instead of items, because a rundown's row list is built as the pour reaches it.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.flow.section_types import Section, SectionGroup
from tests.curated_fixture import EDITIONS, load_editions, load_facts
from tests.test_curated_pour import (
    A4,
    RUNDOWN_BLOCK_PX,
    _rundown_parts,
    _sections_of,
    at,
    box,
    frame,
    section,
    slack_of,
    style,
)


def test_a_rundown_group_name_keeps_two_rows() -> None:
    """§7.3: a group name may not end a column: it keeps the two rows under it.

    The style's `group_name` row says `keep_with: 2`, so a column that can hold the name and
    one row still moves the name on: a page never prints a group's name with nothing (or one
    line) under it, and the counts it states stay true of the rows a reader can see.
    """
    from app.curated.flow.columns import need

    poured = at(
        section(),
        Section(
            name="rundown",
            section_id="rundown",
            items=(),
            groups=(
                SectionGroup(
                    label="To read",
                    rows=tuple(box(60, item_id=f"a{i}", group_id="rundown:read") for i in range(6)),
                    head=lambda n: box(36, group_id="rundown:read"),
                ),
            ),
            head_of=lambda n: (),
        ),
    )
    assert poured.pages, "the rundown pours"
    run = next(one for one in _sections_of("heavy") if one.name == "rundown")
    head = run.groups[0].head(3)
    assert head.keep_with == 2, "the style's group_name row"
    rows = [box(60) for _ in range(3)]
    assert need([head, *rows], 0) == head.height_px + 60 + 60, (
        "the name needs two rows to follow it"
    )


def test_a_page_that_falls_short_starts_the_rundown_rows_of_its_own_group() -> None:
    """§7.4 step 6 (`flow.js`'s `filler()`): the last line of a short page is not white space.

    The page keeps what it printed, then the rule, the group's name and as many of that
    group's rows as fit, leveled in two columns. The rows leave the rundown, so its group head
    counts what is left; a page before the rundown may never take another group's rows.

    The page here is a notice's, not a body's: a page that prints a body's words is that
    piece's page and takes no rundown row (curated-edition-design §13, pinned in
    `test_curated_main_fill.py`). The filler's own rule is what this pins.
    """
    read = SectionGroup(
        label="To read",
        rows=tuple(box(60, item_id=f"a{i}", group_id="rundown:read") for i in range(14)),
        head=lambda n: box(36, group_id="rundown:read"),
    )
    watch = SectionGroup(
        label="To watch",
        rows=(box(60, item_id="v1", group_id="rundown:watch"),),
        head=lambda n: box(36, group_id="rundown:watch"),
    )
    run = Section(
        name="rundown",
        section_id="rundown",
        items=(),
        groups=(read, watch),
        head_of=lambda n: (),
        feature_groups={"f1": "To read"},
    )
    poured = at(section(box(600, item_id="f1", group_id="notice:f1")), run)
    printed = {p.item_id for p in poured.pages[0].primitives if p.item_id is not None}
    taken = sorted(item for item in printed if item.startswith("a"))
    assert taken, "the page that fell short starts its group's rundown rows"
    assert "v1" not in printed, "a page takes the rows of its own group only"
    assert len(taken) <= 12, "at most twelve rows (§7.4 step 6)"
    page = poured.pages[0]
    assert page.slack_px == slack_of(page)
    later = {p.item_id for later in poured.pages[1:] for p in later.primitives}
    assert set(taken) | later >= set(taken) | {"v1"}, "every row still prints somewhere"


def test_a_section_that_states_one_width_pours_one_column() -> None:
    """The rundown is one block of 520 px, not the page's two 306 px columns (§5, §8.0).

    `magazine.html`'s `.groups{max-width:520px}`: the whole set is one column at the content's
    left edge. Its rows are 58 px tall only there, where a title stands on one line (lane B's
    measurement), so the width is a pour question and not a restyle.
    """
    tall = replace(section(*[box(400) for _ in range(4)]), width_px=RUNDOWN_BLOCK_PX)
    poured = at(tall)
    xs = {primitive.x_px for page in poured.pages for primitive in page.primitives}
    assert xs == {frame().margin_left_px}, "one column, at the content's left edge"
    assert len(poured.pages) == 2, "two items a page in one column"


def test_the_rundown_of_a_fixture_edition_is_one_block() -> None:
    """Composed: the rundown is one 520 px block at the content's left edge.

    Inside it a row has its own two columns (a title, and the length at the right), which is
    the block's business; what the pour decides is the block: it starts at the margin and its
    right edge is 520 px along, never the page's 306 px column.
    """
    from app.curated.flow import compose

    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS["watching"])
    plan = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id=A4)
    rows = [part for page in plan.pages for part in _rundown_parts(page)]
    assert rows, "the edition prints a rundown"
    assert min(part.x_px for part in rows) == frame().margin_left_px, "left-aligned, not centred"
    right = max(part.x_px + part.w_px for part in rows)
    assert right == frame().margin_left_px + RUNDOWN_BLOCK_PX, "the block is 520 px wide"


def test_a_page_that_falls_short_takes_its_rows_in_the_block_s_column() -> None:
    """A short page's rows are the rundown's block too, so they stand in its one column.

    The page is a notice's, not a body's: a body's page takes no rundown row (§13).
    """
    read = SectionGroup(
        label="To read",
        rows=tuple(box(60, item_id=f"a{i}", group_id="rundown:read") for i in range(14)),
        head=lambda n: box(36, group_id="rundown:read"),
    )
    run = Section(
        name="rundown",
        section_id="rundown",
        items=(),
        groups=(read,),
        head_of=lambda n: (),
        width_px=RUNDOWN_BLOCK_PX,
    )
    poured = at(section(box(600, item_id="f1", group_id="notice:f1")), run)
    page = poured.pages[0]
    taken = [part for part in page.primitives if (part.item_id or "").startswith("a")]
    assert taken, "the page that fell short starts its group's rows"
    assert {part.x_px for part in taken} == {frame().margin_left_px}, "in the block's column"
