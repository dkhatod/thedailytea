"""The pour, page by page: page kit §7.2's procedure, and the moves of §7.5.

`sections.py` decides what a section holds; this file decides what a page holds. The
seven editions' page-by-page oracle is `test_curated_parity.py`. These tests pin the
procedure itself on small made pages, where one rule can be read in one assertion: when a
page closes, whose lines share a column, and where the notes of a feature go.
"""

from __future__ import annotations

from dataclasses import replace
from functools import cache

import pytest

from app.curated.contracts.page_plan import TextLine
from app.curated.flow.blocks import Part
from app.curated.flow.columns import Item
from app.curated.flow.pieces import box_of, gap
from app.curated.flow.plan import Edition
from app.curated.flow.pour import Poured, pour
from app.curated.flow.section_types import Section, SectionGroup
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import EDITIONS, load_editions, load_facts

#: The frame the baseline was drawn in: 646 px of content in two 306 px columns.
A4 = "a4"

#: The rundown's one block (`magazine.html`'s `.groups{max-width:520px}`), which the mockup's
#: 58 px row is measured at (§5, §8.0).
RUNDOWN_BLOCK_PX = 520


@cache
def style():
    return load_style()


@cache
def frame():
    return next(f for f in style().frames if f.frame_id == A4)


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


def box(
    height_px: int,
    *,
    keep_with: int = 0,
    tie: bool = False,
    item_id: str | None = None,
    group_id: str | None = None,
    note_n: int | None = None,
) -> Item:
    """One unbreakable item of a given height: the pour's unit, without a style block."""
    part = _part(height_px, lines=(TextLine(text="x", width_px=8),))
    return box_of((part,), keep_with=keep_with, item_id=item_id, group_id=group_id, note_n=note_n)


def section(*items: Item, name: str = "article", head: tuple[Part, ...] = ()) -> Section:
    """One section of the made edition: a stream, and the head it stands under."""
    return Section(name=name, section_id=name, items=items, head=head)


def at(*sections: Section) -> Poured:
    """Pour a made edition, whose first body page is page 2 (the cover is page 1)."""
    return pour(
        sections,
        style=style(),
        frame=frame(),
        cuts=cuts(),
        edition=Edition(edition_id="probe", section="article", item_id="x"),
        offset=1,
    )


def column_x(page, index: int) -> int:
    """The left edge of a column on a page."""
    return frame().margin_left_px + index * (frame().columns_px[0] + frame().gutter_px)


def bottom() -> int:
    """The foot of the flow, where a page's content may end."""
    return frame().height_px - frame().margin_bottom_px


def slack_of(page) -> int:
    """What a page leaves at its foot, measured off the primitives it prints.

    The running head and the folio stand in the frame's margins, not in the flow: the head
    is above the flow's top and the folio below its foot, so neither is content to measure.
    """
    deepest = max(
        (
            p.y_px + p.h_px
            for p in page.primitives
            if p.role != "folio" and p.y_px >= frame().margin_top_px
        ),
        default=frame().margin_top_px,
    )
    return max(bottom() - deepest, 0)


def test_a_section_that_ends_short_leaves_the_page_open_for_the_next() -> None:
    """§7.2: the next section starts under the one before it, after a rule, on one page.

    `flow.js` closes a page only for a head that must move, an item taller than the page,
    a continuation and the end panel. A section that simply ends high on the page leaves
    the page open, so the next one prints under it, and the page's slack is measured when
    the page actually closes.
    """
    poured = at(section(box(24), box(24)), section(box(24), box(24)))
    assert len(poured.pages) == 1
    assert len([p for p in poured.pages[0].primitives if p.type == "rule"]) == 1
    assert poured.pages[0].slack_px == slack_of(poured.pages[0])


def test_a_note_s_keep_is_dropped_at_the_first_column_s_foot() -> None:
    """§7.3: the notes may open the second column beside the last lines they belong to.

    `flow.js` gives the feature's last line a `keep` and marks it `tie`: a column that ends
    at the foot keeps its last line, and the notes start beside it in the next column. The
    stream must run past this page, or the two columns are levelled and the rule is moot.
    """
    before = [line(78, at_=n) for n in range(37)]
    after = [line(78, at_=n) for n in range(38, 78)]
    poured = at(section(*before, tied_line(37), gap(12), note(1), *after))
    page = poured.pages[0]
    assert line_x(page, "line 37") == frame().margin_left_px
    assert note_x(page) == column_x(page, 1)


def test_a_note_s_keep_binds_in_the_second_column_so_it_never_opens_a_page() -> None:
    """§7.3: the notes never open a page alone: at a foot they move with their last line."""
    filled = [line(77, at_=n) for n in range(38)] + [line(77, at_=n) for n in range(38, 74)]
    poured = at(section(*filled, tied_line(74), gap(12), note(1)))
    assert note_x(poured.pages[0]) is None, "no note on the page the stream starts on"
    assert "line 74" in printed(poured.pages[1])
    assert note_x(poured.pages[1]) is not None


def printed(page) -> str:
    """Every word a page prints, as one string."""
    return " ".join(line.text for p in page.primitives for line in p.lines)


def line_x(page, text: str) -> int:
    """The left edge of the column that prints one line of text."""
    for primitive in page.primitives:
        if any(line.text == text for line in primitive.lines):
            return primitive.x_px
    raise AssertionError(f"{text!r} is not on page {page.n}")


def line(n: int, *, at_: int = 0) -> Item:
    """The `n`th line of a one-paragraph body, as the flow makes it."""
    return Item(
        kind="line",
        height_px=frame().line_px,
        lines=(TextLine(text=f"line {at_}", width_px=8),),
        block_index=0,
        first_line=at_,
        whole_block_lines=n,
        cut=next(iter(cuts())),
        size_px=15,
        line_px=frame().line_px,
        item_id="x",
        group_id="body:0",
    )


def tied_line(at_: int) -> Item:
    """A feature's last line, with the keep `withNotes` puts on it."""
    return replace(line(77, at_=at_), keep_with=1, tie=True)


def note_x(page) -> int | None:
    """The left edge of the page's first note, or None when it prints none."""
    edges = [p.x_px for p in page.primitives if p.note_n is not None]
    return min(edges) if edges else None


def test_a_note_is_named_once_on_the_page_that_prints_it() -> None:
    """A note's number names it: the run's primitives carry it once, on the first.

    A note prints as more than one part (its number, its sentence, who set it by), but it
    is one note. `block_index` is already written on the part that starts a block, for the
    same reason: a reader of the plan, and the parity rig, must count one note once.
    """
    poured = at(section(box(24), note(1), note(2)))
    named = [p.note_n for p in poured.pages[0].primitives if p.note_n is not None]
    assert named == [1, 2]


def test_a_page_that_starts_a_pairing_counts_the_feature_not_the_paired_item() -> None:
    """`Page.feats` is the features a page prints, as the contract says and `flow.js` does.

    A pairing line belongs to the feature it follows: `flow.js` stamps `x.f` (the feature)
    on every item of the feature's stream, the pairing line included, so a page that starts
    a pairing counts its feature and never the paired item. A paired item is in the pairing
    group, and the edition's features unioned over its pages must stay the feature count
    (`check.mjs`'s features row).
    """
    poured = at(
        section(box(24, item_id="f1", group_id="body:f1")),
        section(box(24, item_id="p1", group_id="pairing:f1")),
    )
    assert [page.feats for page in poured.pages] == [["f1"]]


def test_a_full_column_shares_its_leftover_room_between_its_gaps() -> None:
    """§7.5 step 1 (`flow.js`'s `pushCols` limit): a column shorter than the page spreads the rest.

    The browser's page must be as full as it can be: a column that ends above the foot gives
    its leftover room to the gaps in it, six pixels a gap and no more, and a rule 24. Our
    columns ended where their items ended, so every page read emptier than the browser's and
    the edition-wide search read the wrong slack (nopix, reading and morning's page counts).
    """
    poured = at(
        section(
            box(350),
            gap(12),
            box(350),
            gap(12),
            box(350),
            gap(12),
            box(350),
            gap(12),
            box(350),
            gap(12),
            box(350),
        ),
        section(box(24)),
    )
    page = poured.pages[0]
    top = frame().margin_top_px
    # Both columns hold two boxes and one gap: 712 px of items, 200 px to spare, one gap.
    # Six pixels of the room go into each gap, which is what the page reads as full.
    second_box = 350 + 12 + 6
    for column in range(2):
        x = column_x(page, column)
        boxes = sorted(
            p.y_px for p in page.primitives if p.type == "text" and p.x_px == x and p.w_px == 306
        )
        assert boxes == [top, top + second_box], (column, boxes)
    shared = [record for record in page.fit if record.step == 1]
    assert [record.params["shared_px"] for record in shared] == [6, 6], shared


def test_a_gap_grows_by_six_pixels_and_no_more() -> None:
    """§7.5 step 1's limit: six pixels a gap, even when the column leaves much more.

    The move spends spare room on the gaps, but it may not stretch a page's spacing to fill
    it: the four spacing values of §7.1 stay recognisable, so a column with 200 px to spare
    and one gap gains 6 px, not 200. Falsifier: a gap taller than its own height plus six.
    """
    poured = at(
        section(box(350), gap(12), box(350), box(350), box(350), box(350)),
        section(box(24)),
    )
    page = poured.pages[0]
    top = frame().margin_top_px
    x = column_x(page, 0)
    boxes = sorted(p.y_px for p in page.primitives if p.type == "text" and p.x_px == x)
    assert boxes[:2] == [top, top + 350 + 12 + 6], boxes
    shared = [record for record in page.fit if record.step == 1]
    assert [record.params["shared_px"] for record in shared] == [6], shared


def test_a_page_never_prints_past_its_foot_when_a_gap_grows() -> None:
    """§7.5 step 1 shares only the room the page has: the share never passes the foot.

    A page with three pixels to spare shares three, not six: `flow.js` takes the slack over
    what the gaps could hold, so the last box ends exactly on the foot. A wrong share prints
    a box two or three pixels over the foot, which is what the browser never draws.
    """
    poured = at(
        section(
            box(300),
            gap(12),
            box(297),
            box(300),
            box(300),
            box(300),
            box(300),
            box(300),
        ),
        section(box(24)),
    )
    page = poured.pages[0]
    assert page.slack_px == 0, page.slack_px
    assert all(p.y_px + p.h_px <= bottom() for p in page.primitives)
    deepest = max(p.y_px + p.h_px for p in page.primitives if p.x_px == column_x(page, 0))
    assert deepest == bottom(), deepest


def test_a_picture_in_a_head_grows_into_the_room_a_page_leaves() -> None:
    """§7.5 step 2 (`flow.js`'s `close`): a head's picture takes the room a page leaves.

    "Fluff up an album cover ... make artistic statements with the space we have" (owner). A
    page that ends short spends the room on the picture in its head first: the picture keeps
    its aspect, grows until the page is nearly full or its ceiling stops it, and everything
    under it moves down by what it took. Without it every page kept its whole slack, so the
    edition-wide search read a page emptier than the browser's and quiet printed two pages
    where the browser printed three.
    """
    head = (picture_part(352, 235, grow_to=405),)
    poured = at(
        section(box(300), gap(12), box(300), box(300), gap(12), box(300), head=head),
        section(box(24)),
    )
    page = poured.pages[0]
    grown = next(p for p in page.primitives if p.type == "picture")
    assert (grown.w_px, grown.h_px) == (405, 270), (grown.w_px, grown.h_px)
    assert page.slack_px == slack_of(page)
    assert page.slack_px < 40, page.slack_px
    moves = [record for record in page.fit if record.step == 2]
    assert [record.params["grown_px"] for record in moves] == [35], moves


def test_a_picture_that_may_not_grow_is_left_at_its_width() -> None:
    """§7.5 step 2's limit: a picture a style gives no growth keeps the room as slack.

    The move is the style's, not a rule of the pour: a picture at its ceiling, or one no
    `picture_stretch` row describes, stays where the block drew it and the page records the
    room it left (§7.5 step 5), so a page that may not fill itself says so.
    """
    head = (picture_part(352, 235, grow_to=352),)
    poured = at(
        section(box(300), gap(12), box(300), box(300), gap(12), box(300), head=head),
        section(box(24)),
    )
    grown = next(p for p in poured.pages[0].primitives if p.type == "picture")
    assert (grown.w_px, grown.h_px) == (352, 235)
    assert not [record for record in poured.pages[0].fit if record.step == 2]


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


def _sections_of(edition: str) -> list[Section]:
    """The sections a fixture edition builds: the run's group heads carry the style's keep."""
    from app.curated.flow import sections as built
    from app.curated.flow.pieces import item_words  # noqa: F401

    style = load_style()
    return built.build(
        style,
        next(e for e in load_editions() if e.edition_id == EDITIONS[edition]),
        load_facts(),
        cuts(),
        frame_width=646,
        column_width=306,
        gutter_px=34,
    )


def test_a_page_that_falls_short_starts_the_rundown_rows_of_its_own_group() -> None:
    """§7.4 step 6 (`flow.js`'s `filler()`): the last line of a short page is not white space.

    The page keeps what it printed, then the rule, the group's name and as many of that
    group's rows as fit, leveled in two columns. The rows leave the rundown, so its group head
    counts what is left; a page before the rundown may never take another group's rows.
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
    poured = at(section(box(600, item_id="f1", group_id="body:f1")), run)
    printed = {p.item_id for p in poured.pages[0].primitives if p.item_id is not None}
    taken = sorted(item for item in printed if item.startswith("a"))
    assert taken, "the page that fell short starts its group's rundown rows"
    assert "v1" not in printed, "a page takes the rows of its own group only"
    assert len(taken) <= 12, "at most twelve rows (§7.4 step 6)"
    page = poured.pages[0]
    assert page.slack_px == slack_of(page)
    later = {p.item_id for later in poured.pages[1:] for p in later.primitives}
    assert set(taken) | later >= set(taken) | {"v1"}, "every row still prints somewhere"


def note(n: int) -> Item:
    """One note as the flow makes it: two parts, its number and its sentence."""
    parts = (
        _part(20, lines=(TextLine(text=str(n), width_px=8),)),
        _part(40, lines=(TextLine(text="because you like it", width_px=120),)),
    )
    return box_of(parts, item_id="x", group_id=f"note:{n}", note_n=n)


def _part(height_px: int, lines: tuple[TextLine, ...] = ()) -> Part:
    return Part(
        type="text",
        role="body",
        tone="ink",
        cut=next(iter(cuts())),
        size_px=15,
        line_px=24,
        w_px=frame().columns_px[0],
        height_px=height_px,
        lines=lines,
    )


def picture_part(width_px: int, height_px: int, *, grow_to: int) -> Part:
    """A picture in a head: its drawn box, and the widest the style lets it become."""
    return Part(
        type="picture",
        role="picture",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width_px,
        height_px=height_px,
        grow_to_px=grow_to,
    )


def _closed_by_panel(page) -> bool:
    """A page the end panel closes: the panel takes the room, so the page is not short."""
    return any(record.code.startswith("fit.end_panel") for record in page.fit)


@pytest.mark.parametrize("edition", sorted(EDITIONS))
def test_every_page_records_the_slack_it_really_has(edition: str) -> None:
    """A page's `slack_px` is the room under its last row, not the room it had mid-pour.

    The critic and the edition's cost read this number, so a page that is closed while
    another section is still to print on it must not report the earlier foot as its own.
    """
    from app.curated.flow import compose

    plan_ed = next(e for e in load_editions() if e.edition_id == EDITIONS[edition])
    plan = compose(style=style(), plan=plan_ed, facts=load_facts(), frame_id=A4)
    wrong = [
        (page.n, page.slack_px, slack_of(page))
        for page in plan.pages
        if page.role == "body" and not _closed_by_panel(page) and page.slack_px != slack_of(page)
    ]
    assert not wrong, f"{edition}: (page, recorded, measured) {wrong}"


def test_an_item_taller_than_the_page_prints_in_the_first_column() -> None:
    """§7.3: an item taller than the page prints anyway, in one column, and the page says so.

    The pour states one column per frame column when it writes a page; an item that fits no
    column used to be handed over as ONE column against a two-column frame, and the writer's
    strict zip raised instead of the page printing. A pour may never crash on a valid plan.
    """
    poured = at(section(box(1000), box(24)))
    page = poured.pages[0]
    assert page.finding is not None and page.finding.code == "fit.item_taller_than_page"
    tall = next(p for p in page.primitives if p.type == "text")
    assert tall.x_px == frame().margin_left_px, "the tall item stands in the first column"
    assert len(poured.pages) >= 1


def _rundown_parts(page) -> list:
    """Every primitive a rundown prints on a page, but the section's own head."""
    return [
        primitive
        for primitive in page.primitives
        if (primitive.group_id or "").startswith("rundown:")
        and primitive.group_id != "rundown:head"
    ]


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
    """A short page's rows are the rundown's block too, so they stand in its one column."""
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
    poured = at(section(box(600, item_id="f1", group_id="body:f1")), run)
    page = poured.pages[0]
    taken = [part for part in page.primitives if (part.item_id or "").startswith("a")]
    assert taken, "the page that fell short starts its group's rows"
    assert {part.x_px for part in taken} == {frame().margin_left_px}, "in the block's column"


def test_the_watching_day_composes_at_the_phone_frame() -> None:
    """Regression: on the phone frame a section's head and first item exceed a page, and the
    pour moved the section to a new page, re-printed its head, and moved again, forever; the
    process grew to 20 GB (15 November 2026). It must compose, within a bound.
    """
    from app.curated.flow.book import compose, cuts_for

    plan = next(p for p in load_editions() if p.edition_id.endswith("watching"))
    made = compose(
        style=style(), plan=plan, facts=load_facts(), cuts=cuts_for(style()), frame_id="phone"
    )
    assert 0 < len(made.pages) < 40


def test_the_pour_refuses_rather_than_grows_without_bound() -> None:
    """A safety net: however the rules interact, pages never outnumber what the items allow."""
    from app.curated.flow.errors import FlowError
    from app.curated.flow.pour import page_bound

    assert page_bound(items=10) < 1000
    with pytest.raises(FlowError):
        pour(
            [section(box(100))],
            style=style(),
            frame=frame(),
            cuts=cuts(),
            edition=Edition(edition_id="probe", section="article", item_id="x"),
            offset=1,
            max_pages=0,
        )


def deepest_of(page) -> int:
    """The lowest (largest) bottom a page's content reaches."""
    return max(
        (p.y_px + p.h_px for p in page.primitives if p.role != "folio"),
        default=frame().margin_top_px,
    )


def test_an_item_that_cannot_fit_under_its_own_head_starts_the_next_page() -> None:
    """§7.2: a body item too tall for the room its own section's head left starts a new page.

    The head stands on this page and keeps the room it took. Printing the head again on a fresh
    page would leave the same room again, so the stream runs on without it — the same mechanism
    an oversized lead head already uses. Before this, the pour fell through to "an item taller
    than the page prints anyway" and wrote the item into the room that was left, past the foot
    (fullstory phone page 48: an article head leaving 78 px above a 228 px body picture,
    `harness-local/agent-workflow/evidence/chrome4/`).
    """
    room = bottom() - frame().margin_top_px
    head = (
        _part(room - 78, lines=(TextLine(text="head", width_px=8),)),
    )  # the plate head leaves 78 px of the body box
    poured = at(section(box(228), box(24), head=head))
    assert len(poured.pages) == 2, [len(page.primitives) for page in poured.pages]
    assert all(deepest_of(page) <= bottom() for page in poured.pages), [
        (page.n, deepest_of(page), bottom()) for page in poured.pages
    ]
    assert not [page for page in poured.pages if page.finding is not None], (
        "the item fits a page of its own, so no page records a limit"
    )
    second = poured.pages[1]
    assert min(p.y_px for p in second.primitives if p.role != "folio") == (frame().margin_top_px), (
        "the stream opens the new page at the flow's top"
    )
    assert not [p for p in second.primitives if p.lines and p.lines[0].text == "head"], (
        "the head printed once, on the page it stands on"
    )


def test_a_section_with_only_a_header_never_prints_a_page() -> None:
    """A desk head without a story is a contents line, not a page with a folio."""
    head = (
        Part(
            type="text",
            role="label",
            tone="ink",
            cut="",
            size_px=12,
            line_px=14,
            w_px=646,
            height_px=14,
            lines=(TextLine(text="News", width_px=40),),
        ),
    )
    assert at(section(name="briefing", head=head)).pages == []


def test_a_page_does_not_end_with_a_short_rule_stub() -> None:
    """The last thing a reader sees is a story, not a hairline at one column's width."""
    text_part = Part(
        type="text",
        role="body",
        tone="ink",
        cut="",
        size_px=13,
        line_px=16,
        w_px=306,
        height_px=16,
        lines=(TextLine(text="A sentence.", width_px=70),),
    )
    rule_part = Part(
        type="rule",
        role="rule",
        tone="ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=306,
        height_px=1,
        y_px=16,
    )
    item = box_of([text_part, rule_part])
    pages = at(section(item))
    assert pages.pages
    assert pages.pages[-1].primitives[-1].type != "rule"


def test_a_hollow_section_merges_with_the_next_one() -> None:
    """A page that lost art reflows: the next section starts on its foot, not a new page."""
    from dataclasses import replace

    def line() -> Item:
        part = Part(
            type="text",
            role="body",
            tone="ink",
            cut="",
            size_px=13,
            line_px=16,
            w_px=306,
            height_px=16,
            lines=[TextLine(text="A sentence.", width_px=70)],
        )
        return box_of([part])

    first = section(line(), name="lead")
    second = replace(section(line(), name="briefing"), starts_page=True)
    assert len(at(first, second).pages) == 1
