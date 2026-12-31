"""The composer's typesetter: width tables, the measure, and the line breaker.

Decision 2.1 (plan §2.1): the server sets every line and stores where it breaks, so
the reader draws lines and breaks nothing. This package is the whole of that job:
`Cut` and `load_cut` read a committed table, `width_px` measures text with it, and
`break_lines` cuts a body block into the lines a column will take.

The widths are the browser's widths to the pixel only if three things hold: the table
is made from the file the reader draws (§2.6), it states font units rather than
thousandths of an em, and the reader kerns (kerning tightens, so a drawn line cannot
outgrow its box — `font-cuts.md` §5).
"""

from __future__ import annotations

from .lines import (
    GLYPH_MISSING,
    WORD_CUT,
    Line,
    OversetError,
    balance_lines,
    break_lines,
    drawable,
    fit_lines,
    fits_unbroken,
    glyph_reason,
    widest_piece_px,
    width_px,
)
from .table import TABLES, Cut, MetricsError, load_cut

__all__ = [
    "GLYPH_MISSING",
    "TABLES",
    "WORD_CUT",
    "Cut",
    "Line",
    "MetricsError",
    "OversetError",
    "balance_lines",
    "break_lines",
    "drawable",
    "fit_lines",
    "fits_unbroken",
    "glyph_reason",
    "load_cut",
    "widest_piece_px",
    "width_px",
]
