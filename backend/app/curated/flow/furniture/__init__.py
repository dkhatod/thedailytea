"""The pages that are furniture: the cover, the contents, the end panel and the foot.

Page kit §5 names these blocks and their order; §7.6 gives the end panel its three forms.
Each page has its own module here (`cover`, `contents`, `end`), one page a file, because a
page is a whole thing: nothing in this package pours a stream or breaks a column.

`page.py` holds what the three share — rendering a block, stacking, writing a page;
`words.py` holds the words they print. A page returned from here is whole, which is why
the cover may breathe (`Page.air`) and prints on the stock colour (`Page.stock`).
"""

from __future__ import annotations

from .contents import contents_page, contents_page_count, contents_pages
from .cover import cover_holds_pairing, cover_page
from .end import Panel, end_panel
from .head import folio as foot
from .head import head
from .page_build import render as render_block

__all__ = [
    "Panel",
    "contents_page",
    "contents_page_count",
    "contents_pages",
    "cover_holds_pairing",
    "cover_page",
    "end_panel",
    "foot",
    "head",
    "render_block",
]
