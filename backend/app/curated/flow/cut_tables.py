"""The cuts a style draws, loaded from their committed tables.

Split from `book.py` so the composer keeps its budget; `book.cuts_for` re-exports it.
"""

from __future__ import annotations

from app.curated.contracts.style import Style
from app.curated.typeset import Cut, load_cut


def cuts_for(style: Style) -> dict[str, Cut]:
    """Every cut the style draws, loaded from its committed table (§2.6)."""
    return {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}
