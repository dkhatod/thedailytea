"""The measure and the line breaker the composer sets every line with (interface 4).

`width_px` is the table's advances scaled by the size. `break_lines` is a first-fit
breaker: it breaks at a space, after a hard hyphen, and after a dash — the three places
a browser breaks one (UAX #14; page kit §3) — so it never hyphenates, never justifies,
and lands where the reader's own line would land if the reader broke lines at all — it
does not (decision 2.1, plan §2.1).

A piece still wider than the whole measure has none of those break points. A real day
must not be refused for one long word, so the breaker cuts it at the measure and reports
the limit it crossed: the reader sees a line broken inside a word, and the page says why.
One glyph wider than the measure cannot be cut at all; that is a refused input.
"""

from __future__ import annotations

import re
from collections.abc import MutableSequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.errors import Refusal

from .table import Cut, MetricsError

#: The reason a line records when a word was cut at the measure: `{kind, code, params}`.
WORD_CUT = "fit.word_wider_than_measure"


class OversetError(Refusal):
    """A glyph is wider than the measure: no line can hold it, so the input is refused."""


@dataclass(frozen=True)
class Line:
    """One measured line: the words it prints and the width they take."""

    text: str
    width_px: float


#: The dashes a browser breaks after: the en dash and the em dash (UAX #14's BA and B).
DASHES = "\u2013\u2014"
#: An unbreakable piece of text. A dash or a hard hyphen stays with the piece before it
#: (page kit §3), so `well-known` offers one break, after `well-`, and `Saturday—but` one,
#: after the em dash.
PIECE = re.compile(rf"[^\s{DASHES}-]*[{DASHES}-]+(?=\S)|[^\s{DASHES}-]+")


def width_px(text: str, cut: Cut, size_px: int) -> float:
    """The width of `text` set in `cut` at `size_px`, in px: its advances scaled.

    One error names **every** character no table in the chain measures (the owner's rule,
    DK0370 15:43): a missing advance is never measured by guess, and one round is enough
    to report them all.
    """
    missing = sorted({char for char in text if not cut.has(char)})
    if missing:
        named = ", ".join(f"{char!r} (U+{ord(char):04X})" for char in missing)
        raise MetricsError(f"cut `{cut.cut}` has no advance for {named}")
    return sum(cut.advance(char) for char in text) * size_px / cut.upem


def _pieces(text: str) -> list[tuple[str, bool]]:
    """(piece, follows a space) for every unbreakable piece of `text`, in order."""
    pieces: list[tuple[str, bool]] = []
    for word_number, word in enumerate(text.split()):
        for index, piece in enumerate(PIECE.findall(word)):
            pieces.append((piece, index == 0 and word_number > 0))
    return pieces


def _longest_prefix(piece: str, cut: Cut, size_px: int, room_px: float) -> int:
    """How many leading characters of `piece` fit in `room_px`, counting from zero."""
    units = 0.0
    for index, char in enumerate(piece):
        units += cut.advance(char)
        if units * size_px / cut.upem > room_px:
            return index
    return len(piece)


def _word_cut(piece_px: float, measure_px: float, characters: int) -> Reason:
    """The limit a cut word crossed, as the reason a page records (`AGENTS.md`)."""
    return Reason(
        kind="limit",
        code=WORD_CUT,
        params={
            "word_px": round(piece_px),
            "measure_px": round(measure_px),
            "characters": characters,
        },
    )


def break_lines(
    text: str,
    cut: Cut,
    size_px: int,
    measure_px: float,
    *,
    findings: MutableSequence[Reason] | None = None,
) -> list[Line]:
    """Cut `text` into lines no wider than `measure_px`, first fit, never hyphenating.

    A piece wider than the whole measure is cut at the measure, character by character,
    and `findings` — when the caller keeps one — receives the limit it crossed as a
    structured reason. The piece's words are not in it; its numbers are.
    """
    lines: list[Line] = []
    current, width = "", 0.0
    space = width_px(" ", cut, size_px)
    for piece, spaced in _pieces(text):
        gap = space if current and spaced else 0.0
        piece_width = width_px(piece, cut, size_px)
        if width + gap + piece_width <= measure_px:
            current += (" " if gap else "") + piece
            width += gap + piece_width
            continue
        if piece_width <= measure_px:
            if current:
                lines.append(Line(current, width))
            current, width = piece, piece_width
            continue
        # Wider than the whole measure: cut it where the lines end rather than refuse the day.
        characters = len(piece)
        while piece:
            gap = space if current and spaced else 0.0
            taken = _longest_prefix(piece, cut, size_px, measure_px - width - gap)
            if taken == 0 and current:
                # No room left on this line for even one character of it.
                lines.append(Line(current, width))
                current, width = "", 0.0
                continue
            if taken == 0:
                # One glyph wider than the whole measure: nothing can hold it.
                raise OversetError(
                    f"`{piece[0]}` is {piece_width:.2f} px, wider than the {measure_px} px measure"
                )
            current += (" " if gap else "") + piece[:taken]
            width += gap + width_px(piece[:taken], cut, size_px)
            piece = piece[taken:]
            lines.append(Line(current, width))
            current, width = "", 0.0
        if findings is not None:
            findings.append(_word_cut(piece_width, measure_px, characters))
    if current:
        lines.append(Line(current, width))
    return lines
