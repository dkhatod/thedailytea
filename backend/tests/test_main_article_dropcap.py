"""The main's drop cap reaches the page: the opener row states it, the plan draws it.

One confident initial on the first body paragraph (THE-PAINTING's Reading anatomy, owner
rule 1). The pour splits a paragraph into one item per line, so the cap has to ride the
paragraph's first line all the way to the printed primitive, or the page draws none.
"""

from __future__ import annotations

from app.curated.flow.book import cuts_for
from app.curated.flow.page_primitives import column_primitives
from app.curated.flow.column_items import body_items
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _first_line(drop_cap: bool):
    items = body_items(
        STYLE, facts("deep", minutes=6, words=600, ways=3), CUTS, 306, drop_cap=drop_cap
    )
    return next(item for item in items if item.kind == "line")


def test_the_opener_row_s_initial_reaches_the_printed_primitive() -> None:
    """A paragraph's first line carries the style's initial, and the primitive states it."""
    first = _first_line(drop_cap=True)
    assert first.initial_lines == STYLE.types["body-dropcap"].initial_lines
    primitives, _ = column_primitives([first], 74, 107, 306)
    assert primitives[0].initial_lines == first.initial_lines


def test_a_paragraph_later_in_the_body_carries_no_initial() -> None:
    """Only the first body paragraph opens with a cap (an opener row's value, never a branch)."""
    items = body_items(STYLE, facts("deep", minutes=6, words=600, ways=3), CUTS, 306, drop_cap=True)
    lines = [item for item in items if item.kind == "line"]
    first_block = lines[0].block_index
    later = next(item for item in lines if item.block_index != first_block)
    assert later.initial_lines is None


def test_a_pour_with_no_drop_cap_draws_none() -> None:
    """A style row without the cap prints a plain first paragraph."""
    assert _first_line(drop_cap=False).initial_lines is None
