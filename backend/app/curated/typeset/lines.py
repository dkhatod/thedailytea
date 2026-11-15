"""The measure and the line breaker the composer sets every line with (interface 4).

`width_px` is the table's advances scaled by the size. `break_lines` is a first-fit
breaker: it breaks at a space or after a hard hyphen and nowhere else, so it never
hyphenates, never justifies, and lands where the reader's own line would land if the
reader broke lines at all — it does not (decision 2.1, plan §2.1).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .table import Cut, MetricsError


class OversetError(ValueError):
    """A word is wider than the measure: a refused input in step 1, not a cut line."""


@dataclass(frozen=True)
class Line:
    """One measured line: the words it prints and the width they take."""

    text: str
    width_px: float


#: An unbreakable piece of text. A hard hyphen stays with the piece before it
#: (page kit §3), so `well-known` offers one break, after `well-`.
PIECE = re.compile(r"[^\s-]*-+(?=\S)|[^\s-]+")


def width_px(text: str, cut: Cut, size_px: int) -> float:
    """The width of `text` set in `cut` at `size_px`, in px: its advances scaled.

    One error names **every** character no table in the chain measures (the owner's rule,
    DK0370 15:43): a missing advance is never measured by guess, and one round is enough
    to report them all.
    """
    missing = sorted({char for char in text if not cut.has(char)})
    if missing:
        raise MetricsError(
            f"cut `{cut.cut}` has no advance for {', '.join(repr(char) for char in missing)}"
        )
    return sum(cut.advance(char) for char in text) * size_px / cut.upem


def _pieces(text: str) -> list[tuple[str, bool]]:
    """(piece, follows a space) for every unbreakable piece of `text`, in order."""
    pieces: list[tuple[str, bool]] = []
    for word_number, word in enumerate(text.split()):
        for index, piece in enumerate(PIECE.findall(word)):
            pieces.append((piece, index == 0 and word_number > 0))
    return pieces


def break_lines(text: str, cut: Cut, size_px: int, measure_px: float) -> list[Line]:
    """Cut `text` into lines no wider than `measure_px`, first fit, never hyphenating."""
    lines: list[Line] = []
    current, width = "", 0.0
    for piece, spaced in _pieces(text):
        piece_width = width_px(piece, cut, size_px)
        if current:
            gap = width_px(" ", cut, size_px) if spaced else 0.0
            if width + gap + piece_width <= measure_px:
                current += (" " if spaced else "") + piece
                width += gap + piece_width
                continue
            lines.append(Line(current, width))
            current, width = "", 0.0
        if piece_width > measure_px:
            raise OversetError(
                f"`{piece}` is {piece_width:.2f} px, wider than the {measure_px} px measure"
            )
        current, width = piece, piece_width
    if current:
        lines.append(Line(current, width))
    return lines
