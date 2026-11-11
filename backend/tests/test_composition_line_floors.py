"""Two thresholds, two kinds, and the ratio that separates them (TASK-DK0321 review).

Q10's split floor is about **text length**, so it re-bases with the measure: a four-box-line
paragraph is 6.9 column lines, and the floor is 7. The furniture floors — a front's start, a last
page's minimum — are about **what a page owes the reader**, measured against the box, and
converting them would be a policy change, not arithmetic.

Both directions are asserted: a short paragraph is never split, a long one still is, and the
conservation guard takes the larger count so no re-measure can loosen either.
"""

from __future__ import annotations

from app.composition.intent.geometry import A4
from app.composition.intent.pagination import (
    SPLIT_MIN_PARAGRAPH_LINES,
    Item,
    _lines_of,
    paginate,
)

LINE = A4.line_px
GAP = A4.para_gap
FILLER = Item(0, "paragraph", A4.capacity(1) - 9 * LINE, lines=30)


def split_of(items, max_pages=10):
    fit = paginate(items, A4, max_pages=max_pages)
    return [f.params for f in fit.findings if f.code == "paragraph.continued"]


def test_the_floor_is_the_column_equivalent_of_q10s_four_box_lines():
    """The division, not a taste: 73 characters a box line, 42.2 a column line."""
    from dataclasses import replace

    from app.composition.intent import furniture

    dense = replace(A4, columns=2, gutter=24.0, measure_w=465.0, body_px=15.0)
    box_chars = dense.chars_per_line  # 73.1: the measure at the box's own font step
    column_chars = furniture.page_grid(dense, furniture.READING, 2).characters  # 42.2
    ratio = box_chars / column_chars
    assert round(ratio, 2) == 1.73, f"box line to column line is {ratio:.2f}"
    assert SPLIT_MIN_PARAGRAPH_LINES == 7, "ceil(4 x 1.73) = 6.9, so seven keeps four box lines out"


def test_a_four_box_line_paragraph_is_never_split():
    """The direction that failed: a short paragraph must survive either measure."""
    short = "A sentence a reader sees as four lines and no more. " * 2
    items = [FILLER, Item(1, "paragraph", 4 * LINE + GAP, lines=4, text=short)]
    assert not split_of(items), "a four-line paragraph is never split (Q10)"


def test_a_long_paragraph_is_still_split():
    """The other direction, or the guard passes by refusing everything."""
    long_text = "A sentence of the story that the reader meets in the order it was written. " * 12
    items = [FILLER, Item(1, "paragraph", 9 * LINE + GAP, lines=12, text=long_text)]
    (record,) = split_of(items)
    assert record["lines_before"] >= 2 and record["lines_after"] >= 2, record


def test_the_guard_takes_the_larger_count():
    """A re-measure can tighten a rule, never loosen it: the stated count and the text's."""
    text = "A sentence of the story that the reader meets in the order it was written. " * 12
    understated = Item(1, "paragraph", LINE, lines=1, text=text)
    over = Item(1, "paragraph", 30 * LINE, lines=30, text="Short.")
    assert _lines_of(understated, A4) > 7, "the text wins when it is longer than the record"
    assert _lines_of(over, A4) == 30, "the record wins when it is longer than the text"
    assert _lines_of(Item(1, "paragraph", 4 * LINE, lines=4), A4) == 4
