"""A story longer than a page is continued, not dropped (TASK-DK0019).

The solver measures per body block, so the split point is the last whole block
that fits: no text is lost, none is printed twice.
"""

from __future__ import annotations

import uuid
from itertools import pairwise

import pytest

from app.composition.errors import EditionPageLimitError
from app.composition.layout import (
    PANEL_HEADER_ROWS,
    ROLES,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    item_blocks,
    place,
    solve,
    text_columns,
)
from app.composition.measure import part_runs, rows_of
from app.composition.page_contract import FIGURE_MAX_ROWS
from app.composition.typography import TypeSpec, lines_of

_PARAGRAPH = "word " * 120


def _story(blocks: int) -> Block:
    parts = tuple(_PARAGRAPH for _ in range(blocks))
    return Block(
        key="lead",
        items=(
            BlockItem(
                item_version_id=uuid.uuid4(),
                text="\n\n".join(parts),
                blocks=parts,
            ),
        ),
    )


def _plan(block_count: int):
    return solve(
        sections=(
            Section(
                key="latest",
                blocks=(_story(block_count),),
                pages=None,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )


def test_oversized_later_block_does_not_publish_a_partial_story() -> None:
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=("short", "long " * 5000),
    )
    plan = solve(
        sections=(Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )
    assert plan.placements == ()
    assert plan.dropped == (item.item_version_id,)


def test_a_story_taller_than_a_page_is_split_across_pages() -> None:
    plan = _plan(60)

    assert not plan.dropped, "a long story must be continued, not dropped"
    assert len(plan.placements) > 1
    assert plan.page_count > 1


def test_every_part_is_numbered_and_the_blocks_are_contiguous() -> None:
    plan = _plan(60)
    parts = plan.placements

    assert [p.part for p in parts] == list(range(1, len(parts) + 1))
    assert {p.parts for p in parts} == {len(parts)}

    # Blocks are consumed in order, each exactly once, with no gap.
    assert parts[0].block_start == 0
    for previous, following in pairwise(parts):
        assert following.block_start == previous.block_end + 1
        assert following.continued_from_page == previous.page
        assert previous.continues_on_page == following.page
    assert parts[-1].block_end == 59


def test_mixed_body_part_ranges_keep_images_and_lists_in_source_order() -> None:
    body = [
        {"kind": "paragraph", "text": "before"},
        {"kind": "image", "url": "https://example.test/photo.jpg"},
        {"kind": "list", "ordered": False, "items": ["first", "second"]},
        {"kind": "paragraph", "text": "after"},
    ]
    blocks = item_blocks({"body": body})
    assert len(blocks) == len(body)
    assert blocks[1] == body[1]
    assert blocks[2] == body[2]
    item = BlockItem(item_version_id=uuid.uuid4(), text="", blocks=blocks)
    plan = solve(
        sections=(Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
    )
    parts = plan.placements
    assert parts[0].block_start == 0
    assert parts[-1].block_end == 3
    assert sum(part.block_end - part.block_start + 1 for part in parts) == 4
    assert sum(part.row_span for part in parts) >= 6, "the image must cost rows"


def test_title_measures_with_a_supported_face_when_body_uses_inter() -> None:
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=({"kind": "paragraph", "text": "body"},),
        title="A title",
    )
    plan = solve(
        sections=(Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),),
        geometry=PageGeometry(),
        type_spec=TypeSpec(family="inter"),
    )
    assert plan.placements[0].row_span >= 3


def test_a_story_that_fits_is_a_single_part() -> None:
    plan = _plan(1)

    assert len(plan.placements) == 1
    assert plan.placements[0].part == 1
    assert plan.placements[0].parts == 1
    assert plan.placements[0].continues_on_page is None
    assert plan.placements[0].continued_from_page is None


# --- The columnar page and media panels (ADR-0017) ---------------------------


def test_a_wide_story_sets_its_body_in_two_columns() -> None:
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=tuple({"kind": "paragraph", "text": "word " * 40} for _ in range(6)),
    )
    wide = place(
        sections=(Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    narrow = place(
        sections=(Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[6]],
        masthead=False,
    )
    # The same copy in half the width needs more rows, not fewer.
    # Six columns set one measure, not two: two columns there hold 19
    # characters, below the contract's minimum measure (docs/page-contract.md).
    assert text_columns(12) == 2
    assert text_columns(6) == 1
    assert text_columns(4) == 1
    assert wide.placements[0].row_span < narrow.placements[0].row_span


def test_a_continuation_takes_the_full_page_width() -> None:
    # A story that starts in a narrow arrangement continues across the whole
    # grid: the later page is its alone, and a wider column is what leaves a
    # readable measure (docs/page-contract.md §3).
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(40)),
        title="A headline",
    )
    plan = place(
        sections=(Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[8]],
        masthead=False,
    )
    first, *later = plan.placements
    assert len(later) > 0, "the story must continue for this to test anything"
    assert first.col_span == 8
    assert {part.col_span for part in later} == {PageGeometry().columns}


def test_a_picture_breaks_the_text_and_costs_its_box() -> None:
    # A photograph prints across the story's whole measure and breaks the text:
    # the paragraph above ends on a row boundary, the picture takes rows of its
    # own, and the paragraph below starts fresh (docs/page-contract.md §6).
    geometry, spec = PageGeometry(), TypeSpec()
    span, columns = 12, text_columns(12)
    with_picture = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=(
            {"kind": "paragraph", "text": _PARAGRAPH},
            {"kind": "image", "url": "https://example.test/photo-1200x800.jpg"},
            {"kind": "paragraph", "text": _PARAGRAPH},
        ),
    )
    rows = rows_of(with_picture, span, geometry, spec, columns=columns)
    measure = geometry.span_px(span)
    box = min(measure * 800 // 1200, FIGURE_MAX_ROWS * spec.leading_px)
    picture_rows = -(-box // spec.leading_px)
    assert rows[1] == picture_rows, "the picture costs its box in page rows"
    # The text above ends on a row boundary before the picture starts.
    assert rows[0] == -(-(lines_of(_PARAGRAPH, spec) + 1) // columns)


def test_a_divider_prints_as_a_line_not_a_photograph() -> None:
    # A Substack divider (1503x65) is a decoration: it prints as a thin line,
    # never inflated to the story's measure.
    geometry, spec = PageGeometry(), TypeSpec()
    divider = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=({"kind": "image", "url": "https://cdn.test/x_1503x65.png"},),
    )
    rows = rows_of(divider, 12, geometry, spec, columns=text_columns(12))
    assert tuple(rows) == (1,), "a divider is one row"
    runs = part_runs(
        divider,
        0,
        0,
        span=12,
        columns=text_columns(12),
        geometry=geometry,
        spec=spec,
        role=ROLES["story"],
    )
    # Alone on its rows there is no column flow to draw it inside, so it prints
    # as a figure: the same one row, drawn standalone (see `_drawable`).
    assert [run["kind"] for run in runs] == ["figure"]
    assert runs[0]["rows"] == 1


def test_a_small_picture_is_never_inflated() -> None:
    # A 120px icon prints at its own size, not stretched across the column.
    geometry, spec = PageGeometry(), TypeSpec()
    icon = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=({"kind": "image", "url": "https://cdn.test/logo-120x90.png"},),
    )
    runs = part_runs(
        icon,
        0,
        0,
        span=12,
        columns=text_columns(12),
        geometry=geometry,
        spec=spec,
        role=ROLES["story"],
    )
    assert [run["kind"] for run in runs] == ["figure"]
    rows = rows_of(icon, 12, geometry, spec, columns=text_columns(12))
    assert rows[0] <= 4, "an icon costs a few rows, not a box"


def test_a_picture_the_renderer_cannot_size_still_spans() -> None:
    # No dimensions in the payload or the URL: print the plate's box, so the
    # page cannot be left with a hole where the picture was.
    geometry, spec = PageGeometry(), TypeSpec()
    unknown = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=({"kind": "image", "url": "https://example.test/photo.jpg"},),
    )
    runs = part_runs(
        unknown,
        0,
        0,
        span=12,
        columns=text_columns(12),
        geometry=geometry,
        spec=spec,
        role=ROLES["story"],
    )
    kinds = [run["kind"] for run in runs]
    assert "figure" in kinds
    figure = next(run for run in runs if run["kind"] == "figure")
    figure_rows = figure["rows"]
    assert isinstance(figure_rows, int) and figure_rows > 1


def test_two_stories_in_one_block_finish_one_before_the_next_starts() -> None:
    # A catch-all block can hold more than one story. Unlike a rail, those
    # stories cannot share a band: each runs onto pages of its own, and the
    # first finishes before the second starts (a newspaper never interleaves).
    def story(title: str) -> BlockItem:
        return BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(24)),
            title=title,
        )

    first, second = story("First"), story("Second")
    plan = place(
        sections=(
            Section(
                key="latest",
                blocks=(Block(key="latest", items=(first, second)),),
                pages=None,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    order = [placement.item_version_id for placement in plan.placements]
    first_parts = [index for index, item in enumerate(order) if item == first.item_version_id]
    second_parts = [index for index, item in enumerate(order) if item == second.item_version_id]
    assert first_parts and second_parts
    assert max(first_parts) < min(second_parts), "one story finishes before the next starts"


def test_a_brief_points_at_the_page_where_its_story_prints() -> None:
    # The front page is a shop window: a brief is one part and names the page
    # where the same item prints in full (docs/page-contract.md §3).
    version = uuid.uuid4()
    brief = BlockItem(
        item_version_id=version,
        text="",
        blocks=({"kind": "paragraph", "text": "One line of brief copy."},),
        title="The story",
    )
    full = BlockItem(
        item_version_id=version,
        text="",
        blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(24)),
        title="The story",
    )
    lead = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(40)),
        title="The lead",
    )
    plan = place(
        sections=(
            Section(
                key="front",
                pages=1,
                blocks=(
                    Block(key="lead", items=(lead,), style="lead"),
                    Block(key="rail", items=(brief,), style="brief"),
                ),
            ),
            Section(
                key="latest",
                blocks=(Block(key="latest", items=(full,)),),
                pages=None,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[8, 4], [12]],
        masthead=False,
    )
    teaser = next(p for p in plan.placements if p.block_key == "rail")
    printed = next(p for p in plan.placements if p.block_key == "latest")
    assert teaser.parts == 1, "a brief is atomic"
    assert teaser.continues_on_page == printed.page
    assert printed.part == 1


def test_a_rail_shares_the_band_with_the_lead() -> None:
    # The front page of the study: a lead story and a rail beside it. A story
    # that continues must not take the band the rail needs on the same page.
    story = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(20)),
        title="The lead",
        summary="A deck under the headline.",
        byline="By Someone",
    )
    rail = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            blocks=({"kind": "paragraph", "text": "One line of brief copy goes here."},),
            title=f"Brief {index}",
        )
        for index in range(4)
    )
    plan = place(
        sections=(
            Section(
                key="front",
                pages=1,
                blocks=(
                    Block(key="lead", items=(story,), style="lead"),
                    Block(key="rail", items=rail, style="brief"),
                ),
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[8, 4]],
        masthead=False,
    )
    assert not plan.dropped, "the rail prints beside the lead, not after it"
    lead_span_one = plan.placements[0]
    rail_parts = [part for part in plan.placements if part.block_key == "rail"]
    assert lead_span_one.col_span == 8
    assert {part.page for part in rail_parts} == {lead_span_one.page}
    assert all(part.col_span == 4 and part.col == 8 for part in rail_parts)
    assert all(part.row >= lead_span_one.row for part in rail_parts), "the rail sits in the band"
    # The story continues at full width, on pages of its own.
    later = [part for part in plan.placements if part.item_version_id == story.item_version_id]
    assert len(later) > 1
    assert {part.col_span for part in later[1:]} == {PageGeometry().columns}


def test_a_jump_line_is_charged_only_when_a_story_splits() -> None:
    def first_part(item: BlockItem) -> tuple[int, tuple[int, ...], int]:
        plan = place(
            sections=(
                Section(key="latest", blocks=(Block(key="lead", items=(item,)),), pages=None),
            ),
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[12]],
            masthead=False,
        )
        part = plan.placements[0]
        # The item opens the paper, so it prints the lead role the solver used.
        rows = rows_of(
            item, 12, PageGeometry(), TypeSpec(), columns=text_columns(12), role=ROLES["lead"]
        )
        return part.row_span, rows[part.block_start : part.block_end + 1], part.part

    whole = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(2)),
        title="A headline",
    )
    split = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=tuple({"kind": "paragraph", "text": _PARAGRAPH} for _ in range(8)),
        title="A headline",
    )
    # A story that fits on one page prints no jump line, so it pays no row for
    # one. A story that continues prints "Continued on A2" and pays for it.
    whole_span, whole_rows, _ = first_part(whole)
    assert whole_span == sum(whole_rows)
    split_span, split_rows, _ = first_part(split)
    assert split_span == sum(split_rows) + 1, "a split part pays for its jump line"


def test_a_heading_is_measured_in_the_bold_face_it_prints() -> None:
    # Blocks.svelte sets a heading in the headline face at bold. This heading
    # breaks at a line boundary in bold but not in the body weight, so the two
    # measurements disagree and the test can tell them apart.
    text = "before hard private preview beside dawn recon beside press motion neighborhood egret"
    rail = 4  # a rail is one column of the grid: 216px at A4
    assert text_columns(rail) == 1
    assert lines_of(text, TypeSpec(column_px=216)) < lines_of(
        text, TypeSpec(column_px=216, weight=700)
    )

    heading = BlockItem(
        item_version_id=uuid.uuid4(), text="", blocks=({"kind": "heading", "text": text},)
    )
    body = BlockItem(
        item_version_id=uuid.uuid4(), text="", blocks=({"kind": "paragraph", "text": text},)
    )
    heading_rows = sum(rows_of(heading, rail, PageGeometry(), TypeSpec(), columns=1))
    body_rows = sum(rows_of(body, rail, PageGeometry(), TypeSpec(), columns=1))
    assert heading_rows > body_rows, "a heading is measured bold, not as running text"


def test_an_entry_too_tall_for_a_blank_page_is_cut_not_looped() -> None:
    """A stacked entry taller than a page must be cut, never retried forever.

    The bug: `_place_entries` opened a new page whenever nothing fit, and with a
    dynamic section budget that page always existed, so a pathological entry
    spun until the process was killed (found while building the looks fixture).
    """
    huge = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title="Very long title " * 4000,
        item_type="podcast",
    )
    opener = BlockItem(item_version_id=uuid.uuid4(), text="Short.", title="Opener")
    plan = place(
        sections=(
            Section(key="front", blocks=(Block(key="lead", items=(opener,)),), pages=None),
            # Not the paper's opening block, so the implicit lead cannot turn
            # the row block into a story: this must reach `_place_entries`.
            Section(key="listen", blocks=(Block(key="rows", items=(huge,)),), pages=None),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12], [4]],
        masthead=False,
    )
    assert [p.item_version_id for p in plan.placements] == [opener.item_version_id]
    assert [cut.item_version_id for cut in plan.cuts] == [huge.item_version_id]
    assert plan.cuts[0].code == "cut_unplaceable"


def test_a_media_panel_places_picture_tiles_with_a_header() -> None:
    # A panel groups pictures, so its items carry one: a video tile with no
    # thumbnail is not a panel, and the capability gate refuses it a tile.
    tiles = tuple(
        BlockItem(
            item_version_id=uuid.uuid4(),
            text="",
            title=f"Video {n}",
            image_url=f"https://i.example/{n}.jpg",
        )
        for n in range(3)
    )
    plan = place(
        sections=(
            Section(
                key="front",
                blocks=(Block(key="watch", items=tiles, media="video"),),
                pages=None,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )
    assert len(plan.placements) == 3
    assert {p.role for p in plan.placements} == {"tile"}
    assert {p.block_key for p in plan.placements} == {"watch"}
    # One row of three tiles, side by side, below the reserved panel header.
    # (The page starts at row 0: masthead=False and the paper's first page
    # carries no section band.)
    assert {p.row for p in plan.placements} == {PANEL_HEADER_ROWS}
    assert sorted(p.col for p in plan.placements) == [0, 4, 8]
    assert all(p.col_span == 4 for p in plan.placements)


def _video_plan(n_tiles: int):
    tiles = tuple(
        BlockItem(item_version_id=uuid.uuid4(), text="", title=f"Video {k}") for k in range(n_tiles)
    )
    return place(
        sections=(
            Section(
                key="front",
                blocks=(Block(key="watch", items=tiles, media="video"),),
                pages=None,
            ),
        ),
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12]],
        masthead=False,
    )


def test_a_media_panel_continues_across_pages_without_hanging() -> None:
    # Regression: a multi-page panel used to loop forever because the row
    # accumulator was not reset on a fresh page. 30 tiles must place across
    # pages, not hang.
    plan = _video_plan(30)
    assert len(plan.placements) == 30
    assert plan.page_count >= 2
    assert plan.dropped == ()


def test_a_media_panel_at_the_edition_ceiling_fails_without_hanging(page_ceiling) -> None:
    # Parameter-driven: pin the ceiling to 2 and let 500 tiles overflow it, at any default.
    page_ceiling(2)
    with pytest.raises(EditionPageLimitError):
        _video_plan(500)


def test_a_picture_between_two_paragraphs_stays_inline() -> None:
    # With text around it, an inline picture prints inside the column flow.
    geometry, spec = PageGeometry(), TypeSpec()
    item = BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        blocks=(
            {"kind": "paragraph", "text": "Before the picture."},
            {"kind": "image", "url": "https://cdn.test/logo-120x90.png"},
            {"kind": "paragraph", "text": "After the picture."},
        ),
    )
    runs = part_runs(
        item,
        0,
        2,
        span=12,
        columns=text_columns(12),
        geometry=geometry,
        spec=spec,
        role=ROLES["story"],
    )
    kinds = [run["kind"] for run in runs]
    assert "inline" in kinds and "figure" not in kinds, runs
