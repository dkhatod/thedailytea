"""The spread rhythm, proved by two hand-built worlds and then by the corpus's own shapes.

The measure is the outside judge of an edition's pacing (`art-direction-loop.md` step 5):
one dominant piece per spread, a supporting cast in at least two sizes, no run of three
same kinds, no page of one repeated kind, no divider page. A measure that only agrees
with the composer is worthless, so the cases here are deliberately extreme: a spread a
person would call mixed, and the twelve-tile page the owner called monotonous.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.critic.geometry import Box, column_spans, head_band, page_content
from app.curated.critic.rhythm import (
    BAND_LINES,
    DOMINANCE,
    FILL_SHARE,
    Block,
    Kind,
    Spread,
    blocks_of,
    checks_of,
    flatness,
    pacing_of,
    rhythm,
    score,
    spreads_of,
)
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import page, picture, plan_of, rule, text

#: The style and the A4 frame, for the fill check: the body box and the body line height are
#: the style's data, and a page plan carries neither.
STYLE = load_style("magazine")
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")

# --- hand-built pages ------------------------------------------------------------------


def _prose(item_id: str, x: int, y: int, rows: int, w: int = 306) -> list[Primitive]:
    """A paragraph run of `rows` 24 px lines, one body block of an item."""
    return [
        text(x, y + row * 24, w=w, h=24, words=f"line {row}", item_id=item_id, block_index=row)
        for row in range(rows)
    ]


def _tile(item_id: str, x: int, y: int, w: int = 306, h: int = 172) -> list[Primitive]:
    """A picture, a title and a credit: one watch tile."""
    group = f"rundown:desk:watching:{item_id}"
    return [
        picture(x, y, w, h).model_copy(
            update={"item_id": item_id, "picture_item_id": item_id, "group_id": group}
        ),
        text(
            x, y + h + 4, w=w, h=24, role="title", words="A tile", item_id=item_id, group_id=group
        ),
        text(x, y + h + 30, w=w, h=18, role="credit", words="BBC", item_id=item_id, group_id=group),
    ]


def _row(item_id: str, x: int, y: int, h: int = 20) -> list[Primitive]:
    """A rundown row: a title line and a minute, no picture."""
    group = f"rundown:desk:news:{item_id}"
    return [
        text(x, y, w=520, h=h, words="A brief", item_id=item_id, group_id=group),
        text(x + 520, y, w=54, h=18, role="label", words="1 min", item_id=item_id, group_id=group),
    ]


def _lead(item_id: str, x: int = 74, y: int = 107) -> list[Primitive]:
    """A lead's opener: a title, a credit and 20 body lines, with no group on the head."""
    return [
        text(x, y, w=646, h=60, role="title", words="The lead title"),
        text(x, y + 64, w=646, h=20, role="credit", words="Iris Okafor"),
        *_prose(item_id, x, y + 90, 20, w=646),
    ]


def _mixed_spread() -> PagePlan:
    """One spread a person would call mixed: a big article, a tile and a short row.

    Nothing stands beside anything else on these pages, so the alignment and grid checks
    stay out of this spread: it is the case that proves the *mixing* checks pass.
    """
    first = page(1, [*_lead("lead-1"), *_tile("tile-1", 74, 700)], role="body", section="lead")
    second = page(
        2,
        [*_prose("lead-1", 74, 107, 24), *_row("row-1", 414, 700)],
        role="body",
    )
    return plan_of([first, second])


def _grid_page(n: int, tiles: int) -> Page:
    """A page of `tiles` equal tiles in two columns: the twelve-tile grid the owner rejected."""
    height = 172 + 4 + 24 + 30
    primitives: list[Primitive] = []
    for tile in range(tiles):
        column, row = tile % 2, tile // 2
        primitives += _tile(f"tile-{n}-{tile}", 74 + column * 340, 107 + row * height)
    return page(n, primitives, role="body", section="watch_grid")


def test_a_mixed_spread_passes_every_check() -> None:
    """One big piece, a cast in two sizes, three kinds, no single-kind page, no divider."""
    spread = spreads_of(_mixed_spread())[0]
    assert checks_of(spread) == ()
    assert spread.passes


def test_the_dominant_piece_is_named_and_its_lead_is_clear() -> None:
    """The article wins, and by more than the rule's margin: the measure agrees with the eye."""
    spread = spreads_of(_mixed_spread())[0]
    pieces = spread.blocks
    assert pieces[0].kind == "article"
    assert pieces[0].area_px >= DOMINANCE * pieces[1].area_px


def test_a_twelve_tile_page_fails_as_a_grid() -> None:
    """Twelve equal tiles: one repeated kind filling the page, and a run of six."""
    plan = plan_of([_grid_page(1, 6), _grid_page(2, 6)])
    spread = spreads_of(plan)[0]
    codes = [reason.code for reason in checks_of(spread)]
    assert "rhythm.run" in codes
    assert "rhythm.single_kind" in codes
    assert "rhythm.dominance" in codes
    assert not spread.passes
    assert rhythm(plan).score == 0.0


def test_a_page_of_twelve_watch_tiles_fails_alone() -> None:
    """The owner's own example: a page that holds only one repeated block kind."""
    plan = plan_of([_grid_page(1, 6), _grid_page(2, 6)])
    assert [reason.code for reason in checks_of(spreads_of(plan)[0])].count(
        "rhythm.single_kind"
    ) == 2


def test_a_divider_page_without_items_fails() -> None:
    """A page that names no item is a divider, whatever its opener says."""
    opener = page(
        2,
        [
            text(74, 56, w=646, h=25, role="heading", group_id="desk:watching", words="Watching"),
            text(74, 90, w=646, h=18, role="label", group_id="desk:watching", words="12 to watch"),
        ],
        role="body",
        section="desk",
    )
    plan = plan_of([page(1, [*_lead("lead-1")], role="body", section="lead"), opener])
    spread = spreads_of(plan)[0]
    assert "rhythm.divider" in [reason.code for reason in checks_of(spread)]


def test_the_front_matter_is_not_measured() -> None:
    """The cover and the contents are designed, not paced; a spread of them is exempt."""
    cover = page(
        1,
        [text(74, 56, w=646, h=96, role="masthead", words="The Daily Tea")],
        role="cover",
        section="cover",
    )
    contents = page(
        2,
        [text(74, 56, w=646, h=24, role="heading", group_id="contents:list", words="News")],
        role="contents",
        section="contents",
    )
    measured = rhythm(plan_of([cover, contents]))
    assert measured.spreads == ()
    assert measured.exempt == ((1, 2),)


def test_pacing_is_the_largest_share_of_each_spread_in_page_order() -> None:
    """One weight per spread, the biggest block's share of the spread's printed area."""
    plan = plan_of(
        [
            page(1, [*_lead("lead-1")], role="body", section="lead"),
            page(2, [*_prose("lead-1", 74, 107, 24)], role="body"),
            page(3, [*_row("row-1", 74, 107), *_row("row-2", 74, 160)], role="body"),
            page(4, [*_row("row-3", 74, 107), *_row("row-4", 74, 160)], role="body"),
        ]
    )
    weights = pacing_of(rhythm(plan))
    assert len(weights) == 2
    assert weights[0] > weights[1]
    assert weights[0] == 1.0, "a spread that is one article is all one piece"
    assert weights[1] < 0.6, "a spread of equal rows is mostly cast"


def test_a_flat_pacing_series_scores_flatter_than_a_varied_one() -> None:
    """Flatness is the spread of the weights: zero is a paper that never changes pace."""
    flat = rhythm(plan_of([_grid_page(1, 6), _grid_page(2, 6), _grid_page(3, 6), _grid_page(4, 6)]))
    mixed = _mixed_spread()
    varied = rhythm(plan_of([*mixed.pages, _grid_page(3, 6), _grid_page(4, 6)]))
    assert flatness(flat) == 0.0
    assert flatness(varied) > flatness(flat)


def _briefs(left_lines: int, right_lines: int) -> PagePlan:
    """Two briefs side by side, one row, `left_lines` and `right_lines` title lines tall."""
    (left, width), (right, right_width) = column_spans(FRAME)[:2]
    primitives: list[Primitive] = []
    for x, w, lines, item in (
        (left, width, left_lines, "a1"),
        (right, right_width, right_lines, "b1"),
    ):
        group = f"rundown:desk:news:{item}"
        primitives += [
            text(x, 107, w=w, h=24 * lines, words="one", item_id=item, group_id=group),
            text(
                x,
                107 + 24 * lines,
                w=w,
                h=18,
                role="credit",
                words="a byline",
                item_id=item,
                group_id=group,
            ),
            rule(x, 107 + 24 * lines + 18, w=w, item_id=item, group_id=group),
        ]
    return plan_of([page(1, primitives, role="body", section="briefing")])


def _tile_beside_a_brief_stack() -> PagePlan:
    """A tall pictured cell beside a column of stacked briefs whose rules end together.

    The live day's a4 p6: the picture cell and the column's *last* brief share one foot, while
    the column's first brief starts at the picture's own top. A piece-level reading paired the
    tall cell with that first brief and failed a page whose rules actually agree.
    """
    (left, width), (right, right_width) = column_spans(FRAME)[:2]
    group = "rundown:desk:news:tile"
    primitives: list[Primitive] = [
        picture(left, 107, width, 204).model_copy(update={"group_id": group}),
        text(left, 311, w=width, h=40, words="a picture's words", group_id=group),
        text(left, 360, w=width, h=18, role="credit", words="a byline", group_id=group),
        rule(left, 400, w=width, group_id=group),
    ]
    for index, top in enumerate((107, 190, 273)):
        house = f"rundown:desk:news:{index}"
        primitives += [
            text(right, top, w=right_width, h=40, words="a brief", group_id=house),
            text(
                right,
                top + 45,
                w=right_width,
                h=18,
                role="label",
                words="1 min",
                group_id=house,
            ),
            rule(right, 400 if index == 2 else top + 64, w=right_width, group_id=house),
        ]
    return plan_of([page(1, primitives, role="body", section="briefing")])


def _grid(item_count: int) -> PagePlan:
    """A two-column grid of quarter-page cells, filled in reading order, `item_count` cells."""
    spans = column_spans(FRAME)[:2]
    cells: list[Primitive] = []
    for index in range(item_count):
        row, column = divmod(index, 2)
        left, width = spans[column]
        cells.append(
            text(left, 107 + row * 300, w=width, h=240, words="a cell", item_id=f"c{index}")
        )
    return plan_of([page(1, cells, role="body", section="briefing")])


def _two_columns(*, second_share: float) -> PagePlan:
    """One page whose first column fills its body box and whose second stops at `second_share`."""
    content = page_content(FRAME, page(1, [], role="body", section="lead"))
    (left, width), (second_left, second_width) = column_spans(FRAME)[:2]
    height = content.bottom - content.y
    filled = text(left, content.y, w=width, h=height, words="one", item_id="a1", block_index=0)
    short = text(
        second_left,
        content.y,
        w=second_width,
        h=round(height * second_share),
        words="two",
        item_id="a1",
        block_index=1,
    )
    return plan_of([page(1, [filled, short], role="body", section="lead")])


def test_a_page_with_a_forty_percent_empty_column_fails() -> None:
    """The owner's rule: a column stops 40% short of its foot, and the judge says so."""
    spread = spreads_of(_two_columns(second_share=0.6), frame=FRAME)[0]
    underfill = [row for row in checks_of(spread) if row.code == "rhythm.underfill"]
    assert len(underfill) == 1
    assert underfill[0].params["fill"] == pytest.approx(0.6, abs=0.01)
    assert underfill[0].params["allowed_px"] == BAND_LINES * FRAME.line_px
    assert spread.fill < FILL_SHARE
    assert not spread.passes


def test_a_full_two_column_page_passes_the_fill_check() -> None:
    """Both columns reach the foot: no underfill, and no band to report."""
    spread = spreads_of(_two_columns(second_share=1.0), frame=FRAME)[0]
    assert "rhythm.underfill" not in spread.codes
    assert spread.fill == pytest.approx(1.0, abs=0.01)
    assert spread.band_px == 0


def test_the_fill_series_reports_every_measured_spread() -> None:
    """The report's fill series: one number per spread, the lowest column on its pages."""
    second = _two_columns(second_share=1.0).pages[0].model_copy(update={"n": 2})
    measured = rhythm(plan_of([_two_columns(second_share=0.6).pages[0], second]), frame=FRAME)
    assert len(measured.fills) == len(measured.spreads) == 1
    assert measured.fills[0] == pytest.approx(0.6, abs=0.01)


def test_the_front_matter_reports_fill_and_is_never_failed() -> None:
    """A cover's air is drawn, not wasted: it reports its fill and no finding."""
    cover = page(
        1,
        [text(74, 56, w=646, h=400, role="masthead", words="The Daily Tea")],
        role="cover",
        section="cover",
    )
    contents = page(2, [], role="contents", section="contents")
    measured = rhythm(plan_of([cover, contents]), frame=FRAME)
    assert measured.spreads == ()
    assert measured.exempt == ((1, 2),)
    assert len(measured.front) == 1
    assert measured.front[0].fill == 0.0, "the contents page prints nothing, so the spread fills 0"
    assert measured.front[0].failures == (), "a front-matter spread is reported, never failed"


def test_two_briefs_of_three_and_four_title_lines_fail_misaligned() -> None:
    """The owner's grid: unequal title lengths left the cells' rules at different heights."""
    spread = spreads_of(_briefs(left_lines=3, right_lines=4))[0]
    misaligned = [row for row in spread.failures if row.code == "rhythm.misaligned"]
    assert len(misaligned) == 1
    assert misaligned[0].params["bottom_px"] == 24
    assert misaligned[0].params["top_px"] == 0
    assert misaligned[0].params["byline_px"] == 24


def test_a_tall_cell_beside_a_brief_stack_passes_the_alignment_check() -> None:
    """The stack's own run ends on the tall cell's rule, so the row agrees (live a4 p6)."""
    spread = spreads_of(_tile_beside_a_brief_stack())[0]
    assert "rhythm.misaligned" not in spread.codes


def test_equal_height_cells_pass_the_alignment_check() -> None:
    """Two briefs of one length: one top, one foot, one byline height."""
    spread = spreads_of(_briefs(left_lines=3, right_lines=3))[0]
    assert "rhythm.misaligned" not in spread.codes


def test_three_items_in_a_two_by_two_grid_fail_empty_cell() -> None:
    """A 2x2 grid with three items leaves the fourth cell empty while the page has room."""
    spread = spreads_of(_grid(item_count=3), frame=FRAME)[0]
    empty = [row for row in spread.failures if row.code == "rhythm.empty_cell"]
    assert len(empty) == 1
    assert empty[0].params["cells"] == 1
    assert empty[0].params["columns"] == 2


def test_a_complete_grid_has_no_empty_cell() -> None:
    """Four cells in a 2x2 grid: the row is full, and nothing is reported."""
    spread = spreads_of(_grid(item_count=4), frame=FRAME)[0]
    assert "rhythm.empty_cell" not in spread.codes


def test_a_block_knows_where_it_is_so_a_squint_can_be_compared() -> None:
    """A block's box is on the page, so the geometric winner can be shown beside a screenshot."""
    blocks = blocks_of(_mixed_spread().pages[0])
    lead = blocks[0]
    assert isinstance(lead, Block)
    assert lead.kind == "article"
    assert (lead.x_px, lead.y_px) == (74, 107)
    assert lead.w_px == 646


def test_kinds_are_a_closed_set() -> None:
    """Every block states one of the kinds the measure knows, so no shape is silently other."""
    kinds: set[Kind] = {one.kind for page_ in _mixed_spread().pages for one in blocks_of(page_)}
    assert kinds == {"article", "tile", "row"}


def test_a_spread_with_one_block_is_reported_not_failed() -> None:
    """Nothing to mix: the measure says 'single', it does not invent a supporting cast."""
    plan = plan_of([page(1, [*_lead("lead-1")], role="body", section="lead")])
    spread: Spread = spreads_of(plan)[0]
    assert checks_of(spread) == ()
    assert spread.single


#: The `[full-article page][department page]` spread DK0406's diagnosis named: the biggest
#: piece a full page can hold (the body box, 646 x 810 on a4) against the biggest a hero can
#: be (646 x 514). Their ratio is 1.57, so the area rule alone can never pass this spread.
def _pageful_article(share: float) -> PagePlan:
    """A spread whose first page is one article filling `share` of the page's body box."""
    head = head_band(FRAME, page(1, [], role="body", section="lead"))
    assert head is not None, "a body page prints a running head"
    content = page_content(FRAME, page(1, [], role="body", section="lead"))
    flow = Box(content.x, head.bottom, content.w, content.bottom - head.bottom)
    lead = text(
        flow.x,
        flow.y,
        w=flow.w,
        h=round(flow.h * share),
        words="the day's article",
        item_id="lead-1",
        block_index=0,
    )
    hero = text(74, 107, w=646, h=514, words="a hero", item_id="hero-1", block_index=0)
    brief = text(74, 640, w=646, h=60, words="a brief", item_id="row-1")
    return plan_of(
        [
            page(1, [lead], role="body", section="lead"),
            page(2, [hero, brief], role="body", section="briefing"),
        ]
    )


def test_a_block_that_alone_fills_a_page_is_dominant_by_construction() -> None:
    """The squint's own reading: one pageful against a hero is one dominant, not a tie."""
    spread = spreads_of(_pageful_article(1.0), frame=FRAME)[0]
    ranked = sorted(spread.blocks, key=lambda one: one.area_px, reverse=True)
    assert ranked[0].area_px < DOMINANCE * ranked[1].area_px, "the ratio alone would fail"
    assert "rhythm.dominance" not in spread.codes


def test_a_block_that_stops_short_of_its_body_box_still_needs_the_ratio() -> None:
    """Two thirds of a page is not a pageful: the check fails and names the shortfall."""
    spread = spreads_of(_pageful_article(0.6), frame=FRAME)[0]
    dominance = [row for row in spread.failures if row.code == "rhythm.dominance"]
    assert len(dominance) == 1
    assert dominance[0].params["wanted"] == DOMINANCE
    assert dominance[0].params["body_fill"] == pytest.approx(0.6, abs=0.02)


def test_two_pagefuls_are_a_tie_and_the_ratio_still_decides() -> None:
    """Both pages full of one piece each: nobody is dominant, so the area rule speaks."""
    head = head_band(FRAME, page(1, [], role="body", section="lead"))
    assert head is not None, "a body page prints a running head"
    content = page_content(FRAME, page(1, [], role="body", section="lead"))
    height = content.bottom - head.bottom
    pages = [
        page(
            n,
            [
                text(
                    content.x,
                    head.bottom,
                    w=content.w,
                    h=height,
                    words="a page",
                    item_id=f"i{n}",
                    block_index=0,
                )
            ],
            role="body",
            section="lead",
        )
        for n in (1, 2)
    ]
    spread = spreads_of(plan_of(pages), frame=FRAME)[0]
    assert "rhythm.dominance" in spread.codes


def test_a_group_stamped_running_head_is_named_furniture() -> None:
    """The compositor stamps the running head (`head:page`); it is still not a piece."""
    head = text(
        74,
        32,
        w=646,
        h=24,
        role="heading",
        words="News",
        group_id="head:page",
    )
    body = text(74, 107, w=646, h=200, words="the body", item_id="lead-1", block_index=0)
    pieces = blocks_of(page(1, [head, body], role="body", section="lead"))
    assert [piece.item_id for piece in pieces] == ["lead-1"]
    assert all(piece.kind == "article" for piece in pieces)


# --- the spread's entry (the owner's eye, 18 November) ---------------------------------


def _hero(item_id: str, title_px: int, y: int = 107) -> list[Primitive]:
    """A still across the measure with its title: the piece a reader's eye enters by."""
    group = f"rundown:desk:news:{item_id}"
    return [
        picture(74, y, 646, 431).model_copy(
            update={"item_id": item_id, "picture_item_id": item_id, "group_id": group}
        ),
        text(
            74,
            y + 435,
            w=646,
            h=title_px * 2,
            role="title",
            size=title_px,
            words="The entry's title",
            item_id=item_id,
            group_id=group,
        ),
    ]


def _lesser(item_id: str, title_px: int, *, still: int = 0) -> list[Primitive]:
    """A second piece under the entry: its own title, and a still only if it states one."""
    group = f"rundown:desk:news:{item_id}"
    primitives = [
        text(
            74,
            560,
            w=322,
            h=title_px * 4,
            role="title",
            size=title_px,
            words="A lesser story",
            item_id=item_id,
            group_id=group,
        )
    ]
    if still:
        primitives.append(
            picture(420, 560, 300, still).model_copy(
                update={"item_id": item_id, "picture_item_id": item_id, "group_id": group}
            )
        )
    return primitives


def _spread_of(first: list[Primitive], second: list[Primitive]) -> Spread:
    return spreads_of(
        plan_of(
            [
                page(1, first, role="body", section="briefing"),
                page(2, second, role="body", section="briefing"),
            ]
        )
    )[0]


def test_the_entry_is_the_largest_still_not_the_largest_box() -> None:
    """The squint reads a still as one mass and prose as texture: the still is the entry."""
    spread = _spread_of(
        [*_hero("entry-1", 30), *_prose("lead-1", 74, 600, 12, w=646)],
        [*_lesser("lesser-1", 18)],
    )
    entry = spread.entry
    assert entry is not None
    assert entry.item_id == "entry-1"
    assert entry.picture_px == 646 * 431
    assert entry.title_px == 30


def test_a_lesser_piece_set_larger_than_the_entries_title_contests_it() -> None:
    """The live day's pp. 5-6: a 646 px still titled 24 px under a 30 px rival headline."""
    spread = _spread_of([*_hero("entry-1", 24)], [*_lesser("lesser-1", 30)])
    assert spread.contested
    assert rhythm(plan_of([page(1, _hero("entry-1", 24), role="body")])).clarity == 1.0


def test_a_lesser_piece_that_steps_back_leaves_the_entry_uncontested() -> None:
    """The same spread with the cast set under the entry's title: one place to start."""
    spread = _spread_of([*_hero("entry-1", 30)], [*_lesser("lesser-1", 24)])
    assert not spread.contested


def test_a_second_still_at_the_entry_scale_contests_it() -> None:
    """Two stills at one scale are two masses in the squint: the eye enters nowhere."""
    spread = _spread_of([*_hero("entry-1", 30)], [*_lesser("lesser-1", 20, still=530)])
    assert spread.contested


def test_a_small_still_beside_the_entry_is_the_cast() -> None:
    """A still far under the entry's frame is a cast piece, which is what a spread wants."""
    spread = _spread_of([*_hero("entry-1", 30)], [*_lesser("lesser-1", 20, still=120)])
    assert not spread.contested


def test_the_judge_ranks_a_clear_entry_beside_the_pass_share() -> None:
    """`score` is the judge `flow.compose` is handed: the pass share, then the finer readings."""
    pageful = score(plan_of([page(1, [*_hero("entry-1", 30)], role="body")]), FRAME)
    assert pageful[0] == 0.0, "one page that stops short of the foot fails the fill check"
    assert pageful[1] == 1.0, "but the reader still knows where to start"
    assert pageful[2] == 1.0
    muddled = score(
        plan_of(
            [
                page(1, [*_hero("entry-1", 24)], role="body", section="briefing"),
                page(2, [*_lesser("lesser-1", 30)], role="body", section="briefing"),
            ]
        ),
        FRAME,
    )
    assert muddled[0] == 0.0, "the fill check still fails the spread"
    assert muddled[2] == 0.0, "and a lesser piece claims its entry"


def test_the_live_days_fifth_spread_gives_the_reader_one_entry() -> None:
    """The owner read the live day and could not tell what to see first.

    A probe of the real day, not a fixture: it walks the paper the engine composes today and
    asks the judge the owner's question. The judge must name the entry (the still the eye
    goes to) and say whether a rival claims it — before this change it could not see either
    number. The still the eye goes to opens the paper's first measured spread. The page
    numbers are not pinned: Stories7 groups events (the live day 17 -> 11 pages), so the prose
    run's pages moved, and this day carries contested spreads that Lint2's baseline records
    as debt: two on either tree (main 6da2c33a: (9,10),(15,16); Stories7: (5,6),(9,10)).

    B1a keeps the paper's cover and lets each desk draw its own sheets, so the day is 12 pages
    and the exhibit (page 7, 364x212 = 77 168 px2) now faces the watch sheet (page 8,
    320x180 = 57 600 px2): the judge reads the advice as a rival at 0.75 of the entry. That is
    real debt — two dominant pictures on facing pages, which `dominant.split` names and no
    engine rule yet prevents — so the count is pinned at three, named, and a fourth fails.
    It skips when the private corpus is absent.
    """
    from app.curated.flow import compose, cuts_for
    from app.curated.probes.review import CORPUS, real_day_plans

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    day = "live-2026-11-16-refetched-desks"
    plans = {name: (plan, pool) for name, plan, pool in real_day_plans()}
    assert day in plans, "the station composes the live day"
    plan, pool = plans[day]
    facts = {item.item_id: item for item in pool}
    composed = compose(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts_for(style),
        frame_id="a4",
        judge=score,
    )
    # The measured picture desk may refuse a lead's art, so page order no longer
    # guarantees the FIRST spread carries a still. Find the first spread that
    # actually prints one; the rule is about the still, not a pinned spread index.
    spreads = list(spreads_of(composed, frame=frame))
    pictured = [one for one in spreads if one.entry and one.entry.picture_px > 0]
    assert pictured, "the live day still prints a measured still"
    spread = pictured[0]
    entry = spread.entry
    assert entry is not None and entry.picture_px > 0, "the entry is the still the eye goes to"
    contested = [one.pages for one in spreads if one.contested]
    assert len(contested) <= 3, (
        "a rival mass claimed a spread the owner has not seen (the eye has two places to "
        f"start; recorded debt is 3 spreads, now {contested})"
    )
