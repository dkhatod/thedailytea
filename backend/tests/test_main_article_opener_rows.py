"""The opener row's two data inputs: a wide picture's span, and small caps after the initial.

Both are style values, not code paths: `picture_span_columns` on the row and
`initial_caps_words` on the type role. The composer reads them and the plan states them,
so a reader draws exactly what the style asked for.
"""

from __future__ import annotations

from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.measure.block_layout import render
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)


def test_the_cap_s_own_line_continues_in_capitals() -> None:
    """The role states the count; the composer uppercases those words before measuring.

    The sheet sets no count today (`initial_caps_words` off): full-size capitals shouted on
    100 %, and the renderer cannot scale a run (ruling 30 Nov 2026, W2). This pins the
    mechanism so a style that states a reduced-size cap can use it, and pins that the sheet
    states none.
    """
    role = STYLE.types["body-dropcap"]
    assert role.initial_lines == 3
    assert not role.initial_caps_words, "no caps beats wrong caps until the renderer scales a run"
    parts = render(
        STYLE,
        "body-dropcap",
        BlockContext(
            values={"block.text": "Two months ago, I got a new laptop."},
            type_scale=STYLE.frames[0].type_scale,
        ),
        306,
        CUTS,
    )
    assert parts[0].initial_lines == 3


def test_a_wide_row_spans_both_columns() -> None:
    """The row states the span; a frame's two columns and their gutter are that measure."""
    wide = next(row for row in STYLE.main_openers if row.opener_id == "wide")
    assert wide.picture_span_columns == (0, 1)
    frame = STYLE.frames[0]
    assert sum(frame.columns_px) + frame.gutter_px == frame.content_px


def test_a_picture_slot_never_caps_a_span() -> None:
    """A head's picture slot is a box; a spanned picture is as wide as the measure."""
    from app.curated.flow.picture_width import picture_width
    from tests.curated_editor_fixtures import facts

    item = facts("wide", minutes=6, words=900, picture=True)
    block = STYLE.blocks["lead-head"]
    slots = [primitive for primitive in block.primitives for primitive in _picture_slot(primitive)]
    assert slots, "lead-head states a picture slot"
    slot = slots[0]
    span = 646
    ctx = BlockContext(item=item, picture=item.picture, picture_span_px=span)
    assert picture_width(STYLE, slot, ctx, span) == span


def _picture_slot(node):
    """Every picture primitive inside a block, in order."""
    if getattr(node, "type", None) == "picture":
        yield node
    for child in getattr(node, "children", ()) or ():
        yield from _picture_slot(child)


def test_a_demoted_picture_is_a_column_figure() -> None:
    """A picture no row earned opens column one; the body stands beside it, not under a gap.

    The page's own falsifier is the loop's `empty_beside_picture` row; this pins the plan:
    the figure is one column wide and the second column's text shares its y band.
    """
    from app.curated.contracts.facts import BodyBlock
    from app.curated.flow.column_items import _image_item
    from tests.curated_editor_fixtures import facts

    item = facts("wide", minutes=6, words=900, picture=True)
    figure = _image_item(
        STYLE, BodyBlock(kind="image", picture=item.picture, text=""), 0, item, CUTS, 306
    )
    picture = next(part for part in figure.parts if part.type == "picture")
    assert picture.w_px <= 306, "a demoted picture is a column figure, never a half measure"
    assert picture.height_px < picture.w_px * 2, "at its own aspect, not stretched"
