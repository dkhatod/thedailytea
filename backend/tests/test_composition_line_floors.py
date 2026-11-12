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


def test_the_floor_covers_four_lines_at_the_widest_measure_a_stance_draws():
    """The division, not a taste: 62 characters a wide body line at 15px, 42.2 a column line.

    The floor is counted in drawn column lines, and a paragraph a reader reads as short must never
    be split. The widest measure a stance draws is a one-column body, 465px, which holds 62
    characters at the drawn 15px; four of its lines are 248 characters, which is 5.9 column lines,
    so seven keeps it out of a break. (The box's own 657.6px measure holds 87, and no stance draws
    it: TASK-DK0326.)
    """
    from dataclasses import replace

    from app.composition.intent import furniture

    dense = replace(A4, columns=2, gutter=24.0, measure_w=465.0)
    # **The widest one-column measure a stance draws is a close's, not a front's**
    # (`TASK-DK0355`): a front reads in the paper's grid now, so it draws a 316.82px column and
    # 44.7 characters. A close, a turn and a photo essay keep the stance's one-column measure.
    wide_chars = furniture.page_grid(dense, "close").characters
    column_chars = furniture.page_grid(dense, furniture.READING).characters  # 42.2
    four_wide_lines = 4 * wide_chars / column_chars
    assert round(four_wide_lines, 1) == 5.9, (
        f"four wide lines are {four_wide_lines:.1f} column lines"
    )
    assert SPLIT_MIN_PARAGRAPH_LINES == 7, "ceil(5.9) = 6 and 7 is the floor the owner set"
    assert four_wide_lines <= SPLIT_MIN_PARAGRAPH_LINES, "a four-line paragraph is never split"
    # The box's own measure is not a measure a stance draws: it is what a plan states when no
    # stance is chosen, and the published column rule never reads it.
    assert dense.chars_per_line == 87, "the box's whole measure, not a drawn measure"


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
