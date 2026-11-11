"""A pointer prints two headline lines, at the width its row was charged at.

`docs/page-contract.md` §3 bounds a pointer at **two headline lines**, ADR-0045 §5 draws the page
letter inside the same line, and ADR-0053 makes the pointer rows a layout fact: the block reserves
them before the solve, so they cannot grow after it. Together those three say the printed text must
fit the charge. A row charged two lines that prints four is a page taller than its box, and the
composer cannot see it — the walk believes the charge, and the drawer believes it too
(`PlacedSheet.svelte`: "the composer charges a block's entries … so an entry may own half a row
while drawing more than that").

The rule is `page_measure.pointer_headline`: one clip, at the width the row is measured at. It had
no caller. A contents block was drawn by the `line` unit (`looks.py`), which charges
`min(LINE_MAX_LINES, lines_of(title))` and printed the title whole, so a long headline in a rail was
charged two lines and printed five. The measurement was not wrong; the text was never clipped to it.

The falsifying neighbour: a clip taken at one width and measured at another. Every case below reads
the span the plan *charged* (`col_span`, which the walk may widen past the authored span), then
measures the printed headline at that same span — so a clip passed the wrong width fails here rather
than on a page.
"""

from __future__ import annotations

import uuid
from dataclasses import replace

import pytest

from app.composition.arrange import Block
from app.composition.facets import facets_of
from app.composition.layout import BlockItem, LayoutPlan, PageGeometry, Section, place
from app.composition.page_bounds import LINE_MAX_LINES, POINTER_MAX_LINES
from app.composition.typography import TypeSpec, lines_of

#: The bound a pointer row is charged at. The pointer's own bound governs, but a contents block is
#: drawn by the `line` unit today (`looks.py`), so the tighter of the two is what a page pays: two
#: constants that agree now, and a divergence in either direction must show up here.
BOUND = min(POINTER_MAX_LINES, LINE_MAX_LINES)

#: A headline long enough to wrap past two lines in a rail, and short enough to fit a wide one.
LONG = (
    "A city on the edge of a water war nobody has named yet, and the election that decided which"
    " river it was"
)


def _story(title: str) -> BlockItem:
    return BlockItem(
        item_version_id=uuid.uuid4(),
        text="",
        title=title,
        item_type="story",
        facets=facets_of("story", title, {}),
    )


def _plan(span: int, title: str = LONG) -> LayoutPlan:
    """A contents block authored at `span`: one pointer row, and nothing else on the page."""
    return place(
        sections=[Section("front", (Block("inside", (_story(title),), look="contents"),))],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[span]],
        masthead=False,
    )


def _printed(plan: LayoutPlan) -> tuple[str, int]:
    """The headline the plan hands a reader, and the span it was charged at."""
    placement = plan.placements[0]
    facets = placement.display["facets"]
    assert isinstance(facets, dict), "a pointer's placement carries its frozen facets"
    return str(facets["title"]), placement.col_span


def _pointer_spec(span: int) -> TypeSpec:
    """The type a pointer prints in: the ladder's 13 px step on the span's own measure."""
    return replace(TypeSpec(), size_px=13, column_px=PageGeometry().span_px(span))


@pytest.mark.parametrize("authored", [2, 3, 4])
def test_a_pointer_headline_that_wraps_past_two_lines_is_clipped(authored: int) -> None:
    printed, span = _printed(_plan(authored))
    lines = lines_of(printed, _pointer_spec(span))
    assert lines_of(LONG, _pointer_spec(span)) > BOUND, (
        "this case does not wrap past the bound, so it proves nothing"
    )

    assert lines <= BOUND, (
        f"the row is charged {BOUND} lines and this prints {lines}: {printed!r}"
    )
    assert LONG.startswith(printed.removesuffix("…")), (
        "a clip cuts the tail of the headline, and never rewrites the words it keeps"
    )


@pytest.mark.parametrize("authored", [6, 12])
def test_a_pointer_headline_that_fits_is_printed_whole(authored: int) -> None:
    """The negative control: the bound is the width's, not a blanket cut of the text.

    Authored span 6 lands on two lines at the width it is charged at; 12 fits on one.
    """
    printed, span = _printed(_plan(authored))

    assert lines_of(LONG, _pointer_spec(span)) <= BOUND, "this case is not a fit"
    assert printed == LONG
