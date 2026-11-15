"""The pages that are furniture: the cover, the contents, the end panel and the foot.

Page kit §5 names these blocks and their order; §7.6 gives the end panel its three forms.
Each page has its own module here (`cover`, `contents`, `end`), one page a file, because a
page is a whole thing: nothing in this package pours a stream or breaks a column.

`page.py` holds what the three share — rendering a block, stacking, writing a page;
`words.py` holds the words they print. A page returned from here is whole, which is why
the cover may breathe (`Page.air`) and prints on the stock colour (`Page.stock`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..write import parts_primitives
from .contents import contents_page
from .cover import cover_page
from .end import Panel, end_panel
from .page import render as render_block
from .words import edition_words

__all__ = [
    "Panel",
    "contents_page",
    "cover_page",
    "end_panel",
    "foot",
    "render_block",
]


def foot(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    n: int,
    cuts: Mapping[str, Cut] | None = None,
) -> list[Primitive]:
    """The foot line: the paper's name, the page's number and the preset (§5, the folio)."""
    tables = dict(cuts) if cuts is not None else _cuts(style)
    words = {**edition_words(style, plan), "page.n": str(n)}
    parts = render_block(style, "foot", words, frame.content_px, tables)
    share = frame.content_px // 3
    placed = [replace(part, x_px=index * share, y_px=0) for index, part in enumerate(parts)]
    primitives, _ = parts_primitives(
        placed,
        frame.margin_left_px,
        frame.height_px - frame.margin_bottom_px,
        frame.content_px,
    )
    return primitives


def _cuts(style: Style) -> dict[str, Cut]:
    """Every cut the style draws; imported here so furniture does not import the book."""
    from ..book import cuts_for

    return cuts_for(style)
