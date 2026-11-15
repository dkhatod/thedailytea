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
from app.curated.flow.blocks import BlockContext, Part, height_of, render
from app.curated.flow.book import cuts_for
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


def _parts(*primitives: Primitive, w: int = 646, open_: bool = False) -> list[Part]:
    """Render a primitive tree by putting it in a block the style carries for the test."""
    from app.curated.contracts.style import Block

    block = Block(needs=[], primitives=list(primitives))
    style = STYLE.model_copy(update={"blocks": {**STYLE.blocks, "test-block": block}})
    return render(style, "test-block", BlockContext(values={}, open=open_), w, CUTS)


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
    from app.curated.flow.pieces import box_of
    from app.curated.flow.write import item_primitives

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


def test_shares_must_name_one_width_a_child() -> None:
    """A row whose shares do not match its children is refused when the style loads."""
    with pytest.raises(ValueError, match="shares"):
        Primitive(
            type="row",
            shares=[20],
            children=[_text("note-number", "7"), _text("note", "A short note.")],
        )
