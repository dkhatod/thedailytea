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

import math
import re
import unicodedata
import weakref
from collections import Counter
from collections.abc import Mapping, MutableSequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.errors import Refusal

from .table import Cut

#: The reason a line records when a word was cut at the measure: `{kind, code, params}`.
WORD_CUT = "fit.word_wider_than_measure"

#: The reason a text records when a character had to be substituted: one per text, with each
#: codepoint and how often it appeared. A paper may never refuse for a glyph its face lacks (the
#: owner's rule, 16 November), so an uncovered character is drawn as something the face has and the
#: edition says which and how many.
GLYPH_MISSING = "typeset.glyph_missing"

#: What an uncovered character draws as when NFKD has no base the face covers. Small on purpose: an
#: entry is a drawing decision, and the reader draws the substitution because the breaker writes it
#: into the plan's text. A character not named here draws as `?`.
SUBSTITUTIONS: Mapping[str, str] = {
    "\u21a9": "<-",  # leftwards arrow with hook: a return key, common in extracted posts
    "\u21aa": "->",  # rightwards arrow with hook
    "\u2190": "<-",  # leftwards arrow
    "\u2192": "->",  # rightwards arrow
    "\u2191": "^",  # upwards arrow
    "\u2193": "v",  # downwards arrow
    "\u2022": "*",  # bullet
    "\u00a0": " ",  # no-break space: a space the face does not name
}

#: The last resort, and the character it is measured at.
UNKNOWN_CHAR = "?"

#: One day breaks the same text at the same measure thousands of times. The memo is bounded and
#: keeps no caller's findings: a hit replays the reasons into the caller's own list. The weak
#: reference makes a reused `id` of a collected cut a miss.
_LINES_MAX = 16_384
_LINES: dict[
    tuple[object, ...],
    tuple[weakref.ReferenceType[Cut], tuple[Line, ...], tuple[Reason, ...]],
] = {}


class OversetError(Refusal):
    """A glyph is wider than the measure: no line can hold it, so the input is refused."""


@dataclass(frozen=True)
class Line:
    """One measured line: the words it prints and the width they take."""

    text: str
    width_px: float


#: The dashes a browser breaks after: the en dash and the em dash (UAX #14's BA and B).
DASHES = "\u2013\u2014"
#: An unbreakable piece of text. A dash or a hard hyphen stays with the piece before it (page kit
#: §3), so `well-known` offers one break, after `well-`, and `Saturday—but` one, after the em dash.
PIECE = re.compile(rf"[^\s{DASHES}-]*[{DASHES}-]+(?=\S)|[^\s{DASHES}-]+|[{DASHES}-]+")


def width_px(text: str, cut: Cut, size_px: float) -> float:
    """The width of `text` set in `cut` at `size_px`, in px: its advances scaled.

    One error names **every** character no table in the chain measures (the owner's rule,
    DK0370 15:43): a missing advance is never measured by guess, and one round is enough
    to report them all.
    """
    return sum(cut.advance(char) for char in text) * size_px / cut.upem


def _pieces(text: str) -> list[tuple[str, bool]]:
    """(piece, follows a space) for every unbreakable piece of `text`, in order."""
    pieces: list[tuple[str, bool]] = []
    for word_number, word in enumerate(text.split()):
        for index, piece in enumerate(PIECE.findall(word)):
            pieces.append((piece, index == 0 and word_number > 0))
    return pieces


def _longest_prefix(
    piece: str, cut: Cut, size_px: float, room_px: float, tracking_px: float = 0.0
) -> int:
    """How many leading characters of `piece` fit in `room_px`, counting from zero.

    Each character is its advance plus the tracking the line is set with, because a tracked
    line is drawn wider than its bare glyphs (`TypeSpec.tracking_px`).
    """
    units = 0.0
    for index, char in enumerate(piece):
        units += cut.advance(char)
        drawn = units * size_px / cut.upem + tracking_px * (index + 1)
        if drawn > room_px:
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


def _substitute(char: str, cut: Cut) -> str:
    """What the face can draw for a character it has no glyph for.

    The chain is the owner's (16 November): the base character NFKD decomposes to, when the
    face covers it; else the substitution table's entry; else the face's own `?`. A character
    with none of those — a face without a question mark — is dropped rather than refused, and
    the reason still counts it.
    """
    base = "".join(
        part
        for part in unicodedata.normalize("NFKD", char)
        if cut.has(part) and not unicodedata.combining(part)
    )
    if base:
        return base
    if char in SUBSTITUTIONS:
        return SUBSTITUTIONS[char]
    return UNKNOWN_CHAR if cut.has(UNKNOWN_CHAR) else ""


def drawable(text: str, cut: Cut) -> tuple[str, Counter[str]]:
    """The text as this cut can draw it, and how often each uncovered character appeared.

    Nothing is refused: a text is always something the face can set, which is what keeps a
    real day's stray arrow or curly quote from stopping the paper. The counts are the whole
    record of what was substituted — one reason per text, never one per item's words.
    """
    if all(cut.has(char) for char in text):
        return text, Counter()
    missing: Counter[str] = Counter()
    drawn: list[str] = []
    for char in text:
        if cut.has(char):
            drawn.append(char)
            continue
        missing[char] += 1
        drawn.append(_substitute(char, cut))
    return "".join(drawn), missing


def glyph_reason(missing: Counter[str]) -> Reason:
    """The one reason a text states for what it had to substitute: `{kind, code, params}`.

    `params` is one entry per codepoint, its `U+XXXX` code to its count: the codes and the
    counts, and never the words they came from (`AGENTS.md`, structured reasons).
    """
    return Reason(
        kind="limit",
        code=GLYPH_MISSING,
        params={f"U+{ord(char):04X}": count for char, count in sorted(missing.items())},
    )


#: The widest piece already measured, by the cut that measured it: `{(id(cut), text, size_px,
#: tracking_px): (cut, px)}`. The pour asks the same question tens of thousands of times — one body
#: text of the 28 Nov desk day was measured 38 262 times — so the answer is measured once. The cut
#: is held with the answer and checked by identity: an address that a collected cut freed is never
#: read as another cut's table.
_MEASURED: dict[tuple[int, str, float, float], tuple[Cut, float]] = {}

#: Upper bound on the measurement cache: a paper's worth of words, cleared rather than grown.
_MEASURED_LIMIT = 400_000


def widest_piece_px(text: str, cut: Cut, size_px: float, tracking_px: float = 0.0) -> float:
    """The width of the widest unbreakable piece of `text`, as the reader draws it at this size.

    A "piece" is what `break_lines` may not split: a word, with a dash or a hard hyphen kept on
    the piece before it. This is the number that decides whether a measure can hold a line at
    all — a 44 px head in a 141 px column has pieces wider than the column, so every line it
    sets is a cut word.

    Measured once per (cut, text, size, tracking): the arrangement search pours every candidate
    from the same material, so the second pour of a story asks a question the first pour
    answered (measured on the corpus days: 993 030 calls, 1 525 answers). It is a pure function
    of its arguments, and the cut it holds is the cut that answered.
    """
    key = (id(cut), text, size_px, tracking_px)
    held = _MEASURED.get(key)
    if held is not None and held[0] is cut:
        return held[1]
    widest = max(
        (
            width_px(piece, cut, size_px) + tracking_px * len(piece)
            for piece, _spaced in _pieces(drawable(text, cut)[0])
        ),
        default=0.0,
    )
    if len(_MEASURED) >= _MEASURED_LIMIT:
        _MEASURED.clear()
    _MEASURED[key] = (cut, widest)
    return widest


def fits_unbroken(
    text: str, cut: Cut, size_px: float, measure_px: float, tracking_px: float = 0.0
) -> bool:
    """Whether every unbreakable piece of `text` fits `measure_px` at this size, whole.

    The law this states: **a word is never cut.** When this is false the size is wrong for the
    measure, and the caller steps it down (`fit.head_stepped`) or refuses the form
    (`fit.word_too_wide`) rather than printing "Verstapp/en".
    """
    return widest_piece_px(text, cut, size_px, tracking_px) <= measure_px


def fit_lines(
    text: str,
    cut: Cut,
    size_px: float,
    measure_px: float,
    *,
    floor_share: float = 0.45,
    tracking_px: float = 0.0,
    findings: MutableSequence[Reason] | None = None,
) -> tuple[float, list[Line]]:
    """The size the measure can hold, and the lines it sets — one decision, returned together.

    This is the pour's door to the measure law. A caller that asked `break_lines` for lines at a
    size it had already counted the block's height with could break the page by shrinking the
    type afterwards (2026-12-03: two `curated-failed` composes). So the size and the lines leave
    this function as one pair: the caller counts the height from the lines it gets back, and the
    two can never disagree.

    The size follows the measure by exact scaling, `size * measure / widest piece`, which reaches
    the widest legal size in one pass and at most three; a search ladder would be a second
    negotiation. `floor_share` bounds how small it may go; it is a parameter because the honest
    floor
    is "the smallest size this weight may print at", which belongs to the style, not here. The
    default is low enough that a 44 px head in a 141 px cell resolves to 26 px instead of being
    refused — 0.6 refused it, and a refusal is for cells no legal size can serve. When even the
    floor cannot hold a piece the caller is told rather than left with a cut word:
    `fit.word_too_wide`.

    Reasons: `fit.head_stepped {measure_px, word_px, from_px, to_px}` when the size moved, and
    `fit.word_too_wide {measure_px, word_px, size_px}` when the floor cannot hold a piece.
    """
    chosen = size_px
    floor_px = round(size_px * floor_share, 1)
    for _ in range(3):
        piece_px = widest_piece_px(text, cut, chosen, tracking_px)
        if measure_px <= 0 or piece_px <= measure_px:
            break
        # Rounded *down* to a tenth: rounding up put the piece 0.05 px over the measure, so the loop
        # stalled at a size that still cut the word (observed on the fixture below).
        fits = math.floor(chosen * (measure_px / piece_px) * 10) / 10
        exact = max(floor_px, fits)
        if exact >= chosen:
            break
        chosen = exact
    word_px = widest_piece_px(text, cut, chosen, tracking_px)
    if findings is not None and chosen < size_px:
        findings.append(
            Reason(
                kind="layout",
                code="fit.head_stepped",
                params={
                    "measure_px": round(measure_px, 1),
                    "word_px": round(widest_piece_px(text, cut, size_px, tracking_px), 1),
                    "from_px": round(size_px, 1),
                    "to_px": chosen,
                },
            )
        )
    if findings is not None and measure_px > 0 and word_px > measure_px:
        findings.append(
            Reason(
                kind="limit",
                code="fit.word_too_wide",
                params={
                    "measure_px": round(measure_px, 1),
                    "word_px": round(word_px, 1),
                    "size_px": chosen,
                },
            )
        )
    lines = break_lines(text, cut, chosen, measure_px, tracking_px=tracking_px, findings=findings)
    return chosen, lines


def break_lines(
    text: str,
    cut: Cut,
    size_px: float,
    measure_px: float,
    *,
    tracking_px: float = 0.0,
    findings: MutableSequence[Reason] | None = None,
) -> list[Line]:
    """Cut `text` into lines no wider than `measure_px`, first fit, never hyphenating.

    A piece wider than the whole measure is cut at the measure, character by character, and
    `findings` — when the caller keeps one — receives the limit it crossed as a structured
    reason. The piece's words are not in it; its numbers are.

    A character the face has no glyph for is never a refusal: `drawable()` substitutes one it
    can set, the lines carry that substitution (so the reader draws what was measured), and
    `findings` receives one `typeset.glyph_missing` reason with the codepoints and counts.

    `tracking_px` is the gap the line is drawn with after each character: it is added to every
    width this cuts with, so a tracked label is measured as the reader will draw it.
    """
    key = (id(cut), text, size_px, measure_px, tracking_px)
    cached = _LINES.get(key)
    if cached is not None:
        cut_ref, cached_lines, cached_reasons = cached
        if cut_ref() is cut:
            if findings is not None:
                findings.extend(cached_reasons)
            return list(cached_lines)

    reasons: list[Reason] = []
    text, missing = drawable(text, cut)
    if missing:
        reasons.append(glyph_reason(missing))

    def drawn(text: str) -> float:
        """The width the reader draws `text` at: its glyphs, and the tracking after each one."""
        return width_px(text, cut, size_px) + tracking_px * len(text)

    lines: list[Line] = []
    current, width = "", 0.0
    space = width_px(" ", cut, size_px) + tracking_px
    for piece, spaced in _pieces(text):
        gap = space if current and spaced else 0.0
        piece_width = drawn(piece)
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
            taken = _longest_prefix(piece, cut, size_px, measure_px - width - gap, tracking_px)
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
            width += gap + drawn(piece[:taken])
            piece = piece[taken:]
            lines.append(Line(current, width))
            current, width = "", 0.0
        reasons.append(_word_cut(piece_width, measure_px, characters))
    if current:
        lines.append(Line(current, width))
    if len(_LINES) >= _LINES_MAX:
        _LINES.clear()
    _LINES[key] = (weakref.ref(cut), tuple(lines), tuple(reasons))
    if findings is not None:
        findings.extend(reasons)
    return lines


def balance_lines(
    text: str,
    cut: Cut,
    size_px: float,
    measure_px: float,
    *,
    tracking_px: float = 0.0,
) -> list[Line]:
    """Greedy lines rebalanced into the same count, avoiding single-word lines.

    The greedy breaker stays the measure of the line count: the balanced answer never takes
    more lines than first fit, so a block's height cannot grow. Within that count, a dynamic
    walk picks the breaks with the least raggedness and a heavy cost for any one-word line.
    """
    greedy = break_lines(text, cut, size_px, measure_px, tracking_px=tracking_px)
    count = len(greedy)
    if count <= 1:
        return greedy
    if count > 12:
        return greedy
    normal = " ".join(text.split())
    words = normal.split(" ")
    if len(words) < count or len(words) > 40 or " ".join(words) != normal:
        return greedy
    widths: list[list[float]] = [[0.0] * (len(words) + 1) for _ in range(len(words))]
    for i in range(len(words)):
        for j in range(i + 1, len(words) + 1):
            line = " ".join(words[i:j])
            widths[i][j] = width_px(line, cut, size_px) + tracking_px * len(line)
    infinite = float("inf")
    best = [[infinite] * (len(words) + 1) for _ in range(count + 1)]
    back = [[-1] * (len(words) + 1) for _ in range(count + 1)]
    best[0][0] = 0.0
    for k in range(1, count + 1):
        for j in range(1, len(words) + 1):
            for i in range(k - 1, j):
                if best[k - 1][i] == infinite:
                    continue
                width = widths[i][j]
                if width > measure_px:
                    continue
                slack = max(0.0, measure_px - width) / max(1.0, measure_px)
                cost = slack * slack * 100.0
                if j - i == 1:
                    cost += 1000.0
                total = best[k - 1][i] + cost
                if total < best[k][j]:
                    best[k][j] = total
                    back[k][j] = i
    if best[count][len(words)] == infinite:
        return greedy
    breaks: list[int] = []
    j = len(words)
    for k in range(count, 0, -1):
        i = back[k][j]
        breaks.append(i)
        j = i
    breaks.reverse()
    breaks.append(len(words))
    out: list[Line] = []
    for k in range(count):
        i, j = breaks[k], breaks[k + 1]
        line = " ".join(words[i:j])
        out.append(Line(line, widths[i][j]))
    return out
