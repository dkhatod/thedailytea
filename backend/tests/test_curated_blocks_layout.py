"""The block renderer's layout: a stack, a row with shares, a flow that wraps, an open block.

Page kit §5 draws its furniture on a grid the equal-share row cannot express: a note is a
20 px number column beside its words, a wide notice is 306/306 with a 34 px gutter, and a
pairing line is three inline spans that wrap when the kind and the length will not fit.
Page kit §7.3 adds the other half: a block that opens a column drops its top rule and the
space above it.

So `Part` carries where it sits in its block (`x_px`, `y_px`), `height_of` is the deepest
bottom, and the writer places parts that share a line side by side. These tests fix each
of those rules with a block a test writes in code, so a change in the renderer shows up
here before it shows up in a page.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.style import Glue, Primitive
from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.measure.block_layout import height_of, render
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _text(role: str, body: str, glue: int = 0) -> Primitive:
    return Primitive(
        type="text",
        style=role,
        text=body,
        glue=Glue(min_px=glue, ideal_px=glue, max_px=glue) if glue else None,
    )


def _block(*primitives: Primitive):
    """A throwaway block, so a test can write the tree it means to measure."""
    return list(primitives)


def _parts(
    *primitives: Primitive,
    w: int = 646,
    open_: bool = False,
    item=None,
    scale: float = 0.0,
) -> list[Part]:
    """Render a primitive tree by putting it in a block the style carries for the test."""
    from app.curated.contracts.style import Block

    block = Block(needs=[], primitives=list(primitives))
    style = STYLE.model_copy(update={"blocks": {**STYLE.blocks, "test-block": block}})
    return render(
        style,
        "test-block",
        BlockContext(values={}, item=item, open=open_, scale=scale),
        w,
        CUTS,
    )


def picture_item():
    """A fixture item with a 3:2 picture: the shape a notice head draws (§5a)."""
    from tests.curated_fixture import load_facts

    return next(
        item
        for item in load_facts().values()
        if item.picture is not None and item.picture.aspect == "3:2"
    )


def _picture(**slots) -> Primitive:
    """A picture part at the widths a block states, and the scale step it follows."""
    return Primitive(type="picture", **slots)


def test_a_row_gives_a_picture_its_own_width_and_its_words_the_rest() -> None:
    """A picture states its width in the block, so a row gives it that and shares the rest.

    `flow.js`'s wide notice is `grid-template-columns: <w>px minmax(0, 1fr)` where `w` is the
    picture's base times the edition's scale: a static share is wrong at every setting but 0.
    The picture's own slot (its `ideal_px`, the edition's scale, its ceiling) is the width.
    """
    item = picture_item()
    row = Primitive(
        type="row",
        gap_px=34,
        children=[
            _picture(min_px=172, ideal_px=230, max_px=400),
            _text("body", "The words stand beside the picture, in what it leaves."),
        ],
    )
    parts = _parts(row, w=646, item=item)
    picture, words = parts[0], parts[-1]
    assert (picture.x_px, picture.w_px) == (0, 230)
    assert words.x_px == 230 + 34, "the words stand one gutter to the right of the picture"
    assert words.w_px == 646 - 230 - 34


def test_a_row_never_gives_a_picture_more_than_its_half() -> None:
    """A row is a pair: art wider than its half stands above the words, not beside them.

    `flow.js`'s wide notice is `306px minmax(0, 1fr)` with a 34 px gutter in 646 px of
    content: the picture's 306 is exactly half of the 612 the gutter leaves, and the words
    keep the other half. A block that asks for more than half is asking for a stack.
    """
    item = picture_item()
    row = Primitive(
        type="row",
        gap_px=34,
        children=[
            _picture(min_px=264, ideal_px=430, max_px=430),
            _text("body", "The words keep their half of the row."),
        ],
    )
    parts = _parts(row, w=646, item=item)
    picture, words = parts[0], parts[-1]
    assert picture.w_px == 306
    assert words.w_px == 646 - 306 - 34


def test_a_row_s_picture_moves_with_the_edition_scale_and_the_words_take_the_room() -> None:
    """The row is as wide as the page: a smaller picture hands its room to the words."""
    item = picture_item()
    row = Primitive(
        type="row",
        gap_px=34,
        children=[
            _picture(min_px=172, ideal_px=230, max_px=400),
            _text("body", "Smaller art, more words."),
        ],
    )
    parts = _parts(row, w=646, item=item, scale=-1.0)
    picture, words = parts[0], parts[-1]
    assert picture.w_px == 172, "a quarter narrower (230 x 0.75, rounded)"
    assert words.x_px == 172 + 34
    assert words.w_px == 646 - 172 - 34


def test_a_picture_never_draws_past_the_slot_it_stands_in() -> None:
    """§7.1, §5a: a picture is drawn inside its slot, whatever the scale asks for.

    A slot of 260 px with a 352 px ideal and a quarter-step scale to 440 px must draw 260:
    `flow.js` clamps the drawn width to its box after the scale, and a picture wider than its
    column prints over the next one (the x=397 overlap lane C measured).
    """
    item = picture_item()
    parts = _parts(_picture(min_px=172, ideal_px=352, max_px=430), w=260, item=item, scale=1.0)
    assert parts[0].w_px == 260


def test_a_slot_nothing_filled_prints_what_it_can_and_says_so() -> None:
    """Page kit §4: a block that names a slot nothing filled prints its other words and records it.

    A real paper's style and facts can disagree — a block template names a slot the caller does
    not pass — and refusing the day over one slot loses the whole edition. The words print, the
    unfilled slot is dropped, and the part carries a structured reason naming it.
    """
    block = Primitive(
        type="text",
        style="meta",
        text="filled words {nonsense.slot}",
    )
    parts = _parts(block)
    assert parts, "the block still prints its words"
    assert " ".join(line.text for part in parts for line in part.lines) == "filled words"
    finding = parts[0].finding
    assert finding is not None and finding.code == "fit.block_slot_unfilled", finding
    assert finding.params["slot"] == "nonsense.slot"


def test_a_row_gives_each_child_its_share_and_the_gap_between_them() -> None:
    """A row's shares are widths: the note's 20 px column, the gap, then the rest."""
    row = Primitive(
        type="row",
        shares=[20, 0],
        gap_px=8,
        children=[_text("note-number", "7"), _text("note", "You marked Iris Okafor.")],
    )
    parts = _parts(row, w=348)
    assert [(part.x_px, part.w_px) for part in parts] == [(0, 20), (28, 320)]
    assert parts[0].y_px == parts[1].y_px, "a row's parts stand on one line"


def test_a_row_without_shares_still_divides_its_width_equally() -> None:
    """The default is unchanged: two children, two halves, no gutter (§7.1 draws its own)."""
    row = Primitive(
        type="row",
        children=[_text("section", "The rundown"), _text("label", "12 items")],
    )
    parts = _parts(row, w=646)
    assert [(part.x_px, part.w_px) for part in parts] == [(0, 323), (323, 323)]


def test_a_fit_share_gives_a_child_its_natural_width() -> None:
    """A row's `fit` share is the child's own width: a marks row is the marks and their gaps.

    The reference puts the marks and `Episode 8 of 12` on one line: the marks are as wide as
    their squares and the spaces between them, and the words take what the row has left.
    """
    from app.curated.contracts.style import Primitive as StylePrimitive
    from app.curated.flow.block_parts import marks_width
    from tests.curated_fixture import load_facts

    episode = next(
        item for item in load_facts().values() if item.episode is not None and item.of is not None
    )
    row = StylePrimitive(
        type="row",
        shares=["fit", 0],
        gap_px=10,
        children=[StylePrimitive(type="marks"), _text("meta", "Episode 8 of 12")],
    )
    parts = _parts(row, w=646, item=episode)
    marks, words = parts[0], parts[-1]
    assert marks.w_px == marks_width(episode.of)
    assert words.x_px == marks.w_px + 10
    assert words.w_px == 646 - marks.w_px - 10


def test_a_fit_share_gives_a_picture_its_slot_width() -> None:
    """`fit` on a picture is the same rule the no-shares row uses: its own drawn width."""
    item = picture_item()
    row = Primitive(
        type="row",
        shares=["fit", 0],
        gap_px=34,
        children=[_picture(min_px=172, ideal_px=230, max_px=400), _text("body", "Words.")],
    )
    parts = _parts(row, w=646, item=item)
    assert parts[0].w_px == 230
    assert parts[-1].x_px == 230 + 34


def test_a_row_is_as_tall_as_its_tallest_part() -> None:
    """height_of is the deepest bottom, so a row's parts never add up."""
    row = Primitive(
        type="row",
        shares=[306, 306],
        gap_px=34,
        children=[
            _text("band-title", "Lantern Season"),
            _text("meta", "Studio Kiln   9 min to watch"),
        ],
    )
    parts = _parts(row, w=646)
    tall = max(part.y_px + part.height_px for part in parts)
    assert height_of(parts) == tall
    assert height_of(parts) == max(part.height_px for part in parts)


def test_a_glue_is_the_space_above_a_part_and_stacks() -> None:
    """A stack's parts sit one under another, each after its own glue (§7.1)."""
    head = Primitive(
        type="stack", children=[_text("label", "The lead", 24), _text("lead-title", "A title")]
    )
    parts = _parts(head, w=646)
    first, second = parts
    assert first.y_px == 24
    assert second.y_px == 24 + first.height_px
    assert height_of(parts) == second.y_px + second.height_px


def test_a_flow_wraps_its_children_and_spaces_the_lines() -> None:
    """A pairing line is three spans: they stay on one line, or the last one wraps."""

    def line(title: str) -> Primitive:
        return Primitive(
            type="flow",
            gap_px=12,
            row_gap_px=4,
            children=[
                _text("pairing-title", title),
                _text("pairing-meta", "video"),
                _text("pairing-meta", "15 min to watch"),
            ],
        )

    wide = _parts(line("The Watercress Line"), w=306)
    assert len({part.y_px for part in wide}) == 1, "a short line stays on one line"

    narrow = _parts(line("A week of eating from the garden for very little money"), w=306)
    assert len({part.y_px for part in narrow}) == 2, "a long title pushes the rest down"
    rows = sorted({part.y_px for part in narrow})
    assert rows[1] - rows[0] >= 4, "a wrapped flow line keeps its row gap"


def test_an_open_block_drops_its_top_rule_and_the_space_above_it() -> None:
    """A note that opens a column shows no top rule (page kit §7.3, edition.html .rail)."""
    note = Primitive(
        type="stack",
        children=[
            Primitive(type="rule", glue=Glue(min_px=8, ideal_px=8, max_px=8)),
            _text("note", "You marked Iris Okafor as a favourite."),
            _text("setby", "Set by: your favourites", 2),
        ],
    )
    closed = _parts(note, w=320)
    open_ = _parts(note, w=320, open_=True)
    assert closed[0].type == "rule"
    assert open_[0].type == "text"
    assert height_of(closed) - height_of(open_) == 9, "a 1 px rule and its 8 px space"


def test_the_writer_places_a_block_s_part_where_the_block_put_it() -> None:
    """The page draws a row's parts side by side, not one under another (write.py)."""
    from app.curated.flow.column_items import box_of
    from app.curated.flow.page_primitives import item_primitives

    row = Primitive(
        type="row",
        shares=[20, 0],
        gap_px=8,
        children=[_text("note-number", "7"), _text("note", "A short note.")],
    )
    parts = _parts(row, w=348)
    item = box_of(parts, note_n=7)
    primitives, depth = item_primitives(item, x_px=74, top_px=136, w_px=348)
    assert len(primitives) == 2
    assert primitives[0].y_px == primitives[1].y_px
    assert (primitives[0].x_px, primitives[1].x_px) == (74, 102)
    assert depth == 136 + height_of(parts)


def test_a_column_picture_keeps_its_stated_gap_above_a_display_title() -> None:
    """The 12 px under a 1-column picture survives a part that prints nothing (r9 pp14-15).

    The `preview` card — the block a one-column feature prints — states picture, then the
    series label 12 px below it, then the display title. A source that states no series
    leaves that label with no words: `_text` returns nothing, and `_place` dropped the empty
    part together with its glue, so the picture's bottom met the title at 0 px on the
    owner's live day (a4 p15: picture y=107 h=204, title y=311). The glue is the space
    between the picture and the title, not the label's own property, so the title starts
    12 px under the picture on both frames.
    """
    from app.curated.flow.column_items import item_words

    item = picture_item()
    values = item_words(STYLE, item.model_copy(update={"series": None}))
    for width in (306, 342):  # a4's one column, and the phone's
        parts = render(STYLE, "preview", BlockContext(values=values, item=item), width, CUTS)
        picture = next(part for part in parts if part.type == "picture")
        title = next(part for part in parts if part.role == "title")
        gap_px = title.y_px - (picture.y_px + picture.height_px)
        assert gap_px >= 12, f"the title meets the picture at {gap_px} px in {width} px"


def test_shares_must_name_one_width_a_child() -> None:
    """A row whose shares do not match its children is refused when the style loads."""
    with pytest.raises(ValueError, match="shares"):
        Primitive(
            type="row",
            shares=[20],
            children=[_text("note-number", "7"), _text("note", "A short note.")],
        )


def test_a_part_that_names_its_edge_says_so_in_the_plan() -> None:
    """§7.1: `align: right` is the mockup's right-hand column, and the plan carries it.

    A rundown row right-aligns its length in its own column; a group's count stands at the
    block's right edge. The style says which parts do, `Part` carries it, and the writer puts
    it on the primitive the reader draws from, so the reader aligns and measures nothing.
    """
    from app.curated.flow.column_items import box_of
    from app.curated.flow.page_primitives import item_primitives

    title = _text("body", "I fixed the door for a year")
    length = _text("label", "9 min to watch").model_copy(update={"align": "right"})
    parts = _parts(title, length, w=520)
    assert [part.align for part in parts] == ["left", "right"], "the default is the left edge"
    primitives, _ = item_primitives(box_of(parts), x_px=74, top_px=136, w_px=520)
    assert [primitive.align for primitive in primitives] == ["left", "right"]


def test_a_shape_part_prints_a_shape_primitive_with_its_marks() -> None:
    """ADR-0122 item 1: the block language's shape is a plan primitive, not an empty box.

    `blocks.leaf` measured the marks, and the writer had no branch for the part, so it fell
    through to the text writer: the plan carried a text primitive with no lines where the
    shape stood. The reader draws a `shape` primitive (`Shape.svelte`), so the geometry the
    block measured is what the page must get.
    """
    from app.curated.contracts.page_draw import ShapeGeometry
    from app.curated.flow.page_primitives import parts_primitives

    ring = ShapeGeometry(kind="circle", cx=60, cy=60, r=60, fill="ink")
    parts = _parts(
        Primitive(type="shape", shape=(ring,), aspect=1.0, tone="ink"),
        w=120,
    )
    assert [part.type for part in parts] == ["shape"]
    written, _depth = parts_primitives(parts, 0, 0, 120)
    assert written[0].type == "shape"
    assert [mark.kind for mark in written[0].shape] == ["circle"]
    assert written[0].shape[0].r == 60


def test_a_shape_part_with_no_geometry_is_refused_by_name() -> None:
    """A part that says shape and holds no mark draws nothing: refuse it, and name the part.

    The writer is the last place that can tell a shape part from the primitive it would have
    written; without the guard it emitted `shape=[]` (an invisible primitive) or, before the
    branch existed, fell through to the text writer and raised a field error that named a
    column width instead of the part.
    """
    from app.curated.flow.page_primitives import parts_primitives
    from app.curated.flow.placement_errors import FlowError

    bare = Part("shape", "ground", "ink", "", 0, 0, 120, 80, group_id="a-bare-shape")
    with pytest.raises(FlowError, match="no geometry"):
        parts_primitives([bare], 0, 0, 120)
    with pytest.raises(FlowError, match="a-bare-shape"):
        parts_primitives([bare], 0, 0, 120)


def test_a_page_shape_keeps_its_geometry_through_the_pour() -> None:
    """A shape primitive that becomes a part and comes back is the same shape.

    `part_adapter.part_of` maps a desk page's primitives to parts for the pour, and the writer
    maps them back. The reverse mapping read every shape as text, so a page that stated a
    circle printed no circle (ADR-0122 item 1).
    """
    from app.curated.contracts.page_draw import ShapeGeometry
    from app.curated.contracts.page_plan import Primitive as PagePrimitive
    from app.curated.flow.page_primitives import parts_primitives
    from app.curated.flow.pages.part_adapter import items_of

    ring = ShapeGeometry(kind="circle", cx=30, cy=40, r=30, fill="accent")
    page = [
        PagePrimitive(
            type="shape", role="marks", x_px=90, y_px=140, w_px=60, h_px=80, shape=(ring,)
        )
    ]
    items = items_of(page, origin_x=90, origin_y=140)
    assert [part.type for part in items[0].parts] == ["shape"]
    written, _depth = parts_primitives(items[0].parts, 90, 140, 60)
    assert written[0].type == "shape"
    assert tuple(written[0].shape) == (ring,)
    assert (written[0].x_px, written[0].y_px) == (90, 140)


def test_a_half_pixel_type_size_round_trips_through_the_pour() -> None:
    """A type size and its line height are metrics (TypePx), not boxes: a half survives.

    The sheet states 10.5 and 13.5 (`tokens.json`, `block_text._half_up` keeps them), so a page
    primitive that a desk procedure states at those numbers must come back unchanged instead
    of being quantised to 11 and 14 by the round trip.
    """
    from app.curated.contracts.page_plan import Primitive as PagePrimitive
    from app.curated.contracts.page_plan import TextLine
    from app.curated.flow.page_primitives import parts_primitives
    from app.curated.flow.pages.part_adapter import items_of

    page = [
        PagePrimitive(
            type="text",
            role="label",
            x_px=74,
            y_px=100,
            w_px=200,
            h_px=27,
            size_px=10.5,
            line_px=13.5,
            cut="archivo-narrow-600",
            lines=[TextLine(text="A half-set label", width_px=120)],
        )
    ]
    items = items_of(page, origin_x=74, origin_y=100)
    written, _depth = parts_primitives(items[0].parts, 74, 100, 200)
    assert written[0].size_px == 10.5
    assert written[0].line_px == 13.5


def test_a_half_pixel_line_lands_its_box_on_the_half_up_pixel() -> None:
    """A box edge is a whole pixel, and the paper's rule rounds a half UP, not to even.

    12.5 -> 13 and 13.5 -> 14: `write._pixel` is `int(v + 0.5)`, the rule the page has always
    used for a coordinate. Python's `round` would give 12 and 14 (bankers), and a column's
    foot would then drift by a pixel on half the rows that state a half.
    """
    from app.curated.flow.page_primitives import _pixel

    assert _pixel(12.5) == 13
    assert _pixel(13.5) == 14
    assert _pixel(12.4) == 12
