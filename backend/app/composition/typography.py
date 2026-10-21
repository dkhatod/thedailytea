"""Text measurement for the composer (docs/composer-design.md §11).

The composer must know how many lines a block needs before a browser draws it.
Browser measurement depends on installed fonts, so the numbers come from
committed metric tables (``backend/app/composition/metrics``) and every
calculation is integer arithmetic:

    width in milli-px = width_milli_em * size_px

That makes a compose reproducible on any host, which is what "frozen edition"
requires. No I/O here beyond reading a committed JSON file once, at import of
the family.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

METRICS_DIR = Path(__file__).with_name("metrics")

# The closed set of measurable faces. UI faces are included so chrome can be
# measured later; display faces join when a slice sets body type in them.
# The third key is the italic flag: the brief rail body prints italic, and
# italic advances differ from roman, so the composer measures each cut from
# its own table (scripts/gen_font_metrics.py emits the italic cut).
FACE_FILES: dict[tuple[str, int, bool], str] = {
    ("source-serif-4", 400, False): "source-serif-4-400.json",
    ("source-serif-4", 400, True): "source-serif-4-400-italic.json",
    ("source-serif-4", 700, False): "source-serif-4-700.json",
    ("inter", 400, False): "inter-400.json",
}

# Width used for a character the face does not cover. Average lowercase width
# is closer than a nominal 500, but a wrong guess must not silently win: an
# uncovered character is reported by `uncovered()` so a test can catch a face
# that cannot render the pool.
FALLBACK_MILLI_EM = 500

# An em is 1000 thousandths by construction (see scripts/gen_font_metrics.py).
_MILLI = 1000


class UnknownFaceError(LookupError):
    """A type spec named a face the composer cannot measure."""


@dataclass(frozen=True, slots=True)
class TypeSpec:
    """The frozen type spec of one edition (docs/composer-design.md §11)."""

    family: str = "source-serif-4"
    weight: int = 400
    size_px: int = 17
    leading_px: int = 26
    column_px: int = 320
    # Italic cut of the same face. The edition's frozen spec is roman; the
    # rail brief body derives an italic spec at measure time, because the
    # renderer draws that one unit italic (docs/in-brief-rail-design.md).
    italic: bool = False

    def __post_init__(self) -> None:
        if (self.family, self.weight, self.italic) not in FACE_FILES:
            raise UnknownFaceError(
                f"{self.family!r} at weight {self.weight}"
                f"{' (italic)' if self.italic else ''} is not bundled; "
                f"available: {sorted(FACE_FILES)}"
            )
        if self.size_px <= 0 or self.leading_px <= 0 or self.column_px <= 0:
            raise ValueError("size, leading and column width must be positive")

    def to_json(self) -> dict[str, object]:
        """The frozen spec as it is stored on the edition."""
        return {
            "family": self.family,
            "weight": self.weight,
            "size_px": self.size_px,
            "leading_px": self.leading_px,
            "column_px": self.column_px,
        }


@dataclass(frozen=True, slots=True)
class Measurement:
    """What the layout solve needs to know about one run of text."""

    lines: int
    height_px: int

    @property
    def empty(self) -> bool:
        return self.lines == 0


@cache
def _widths(family: str, weight: int, italic: bool = False) -> dict[int, int]:
    path = METRICS_DIR / FACE_FILES[(family, weight, italic)]
    try:
        payload = json.loads(path.read_text())
        return {int(cp): width for cp, width in payload["widths"].items()}
    except (OSError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        # Committed data, shipped with the code: if it is missing or corrupt,
        # the build is broken and composing must stop, not guess.
        raise UnknownFaceError(
            f"metric table {path.name} is unreadable ({exc}); run scripts/gen_font_metrics.py"
        ) from exc


def _width_of(text: str, family: str, weight: int, italic: bool = False) -> int:
    """Width of a string, in milli-em, with no kerning (see §11)."""
    table = _widths(family, weight, italic)
    return sum(table.get(ord(ch), FALLBACK_MILLI_EM) for ch in text)


def uncovered(text: str, spec: TypeSpec) -> set[str]:
    """Characters the face cannot draw, which the fallback width stands in for."""
    table = _widths(spec.family, spec.weight, spec.italic)
    return {ch for ch in text if ord(ch) not in table}


# The letters whose average advance defines "a character" when a page's measure
# is stated in characters (docs/page-contract.md, minimum measure).
_LOWER = "abcdefghijklmnopqrstuvwxyz"


def _char_capacity(spec: TypeSpec) -> int:
    """Column width in milli-px: the budget one line may spend."""
    return spec.column_px * _MILLI


def measure_chars(spec: TypeSpec, column_px: int | None = None) -> int:
    """Characters one line holds at this face and size, by average lowercase width.

    A measure is a fact of the printed face, not a guess: the metric table the
    composer already uses for line counts gives the average advance, and the
    page contract's minimum measure is checked against this number. The mean is
    of the lowercase alphabet, so a line of ordinary prose is what it describes.
    """
    table = _widths(spec.family, spec.weight, spec.italic)
    width = column_px if column_px is not None else spec.column_px
    mean_milli = sum(table.get(ord(ch), FALLBACK_MILLI_EM) for ch in _LOWER) / len(_LOWER)
    return int(width * _MILLI // (mean_milli * spec.size_px))


def _px(milli_px: int) -> int:
    """Round milli-px up to whole px: a line never under-reports its height."""
    return -(-milli_px // _MILLI)


def text_width_px(text: str, spec: TypeSpec) -> int:
    """Width of a string in whole px, rounded up. Used by tests and by the
    layout solve when it has to compare two candidates."""
    return _px(_width_of(text, spec.family, spec.weight, spec.italic) * spec.size_px)


def _wrap_paragraph(paragraph: str, spec: TypeSpec) -> list[str]:
    """Greedy lines for one paragraph.

    Greedy, not optimal: a newspaper column is set greedy, and an optimal
    breaker would make the line count depend on a search whose tie-breaks are
    harder to test. A word longer than the column breaks inside the word, which
    is the only place characters are split.
    """
    budget = _char_capacity(spec)
    space = _width_of(" ", spec.family, spec.weight, spec.italic) * spec.size_px
    lines: list[str] = []
    line = ""
    used = 0

    for word in paragraph.split(" "):
        if not word:
            # A run of spaces collapses; it cannot start a line on its own.
            continue
        width = _width_of(word, spec.family, spec.weight, spec.italic) * spec.size_px
        if width > budget:
            # The word alone overflows: close the current line, fill whole
            # columns with character chunks, keep the remainder open.
            if line:
                lines.append(line)
            chunk = ""
            chunk_px = 0
            for ch in word:
                ch_px = _width_of(ch, spec.family, spec.weight, spec.italic) * spec.size_px
                if chunk and chunk_px + ch_px > budget:
                    lines.append(chunk)
                    chunk, chunk_px = ch, ch_px
                else:
                    chunk += ch
                    chunk_px += ch_px
            line, used = chunk, chunk_px
        elif line and used + space + width > budget:
            lines.append(line)
            line, used = word, width
        else:
            line = f"{line} {word}" if line else word
            used = used + space + width if used else width
    lines.append(line)
    return lines


def wrap(text: str, spec: TypeSpec) -> tuple[str, ...]:
    """The lines a run of text occupies at the spec's column width."""
    if not text:
        return ()
    paragraphs = text.replace("\t", " ").split("\n")
    return tuple(line for para in paragraphs for line in _wrap_paragraph(para, spec))


def measure(text: str, spec: TypeSpec) -> Measurement:
    """Lines and height for one run of text.

    A blank line in the source is a blank line on the page: paragraphs are
    separated by ``\\n`` and each empty one still occupies a line.
    """
    lines = len(wrap(text, spec))
    return Measurement(lines=lines, height_px=lines * spec.leading_px)


def lines_of(text: str, spec: TypeSpec) -> int:
    """Convenience for the layout solve, which mostly needs the count."""
    return measure(text, spec).lines


def clip_to_lines(text: str, spec: TypeSpec, max_lines: int) -> tuple[str, int]:
    """The longest whole-word prefix that fits `max_lines` lines, plus " …".

    The page contract's reading units are defined by a line maximum, so the
    truncation is a measurement, not a character count. Returns the string and
    the lines it occupies, so a caller can charge exactly what prints.
    """
    if not text or max_lines <= 0:
        return "", 0
    if lines_of(text, spec) <= max_lines:
        return text, lines_of(text, spec)
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if lines_of(f"{text[:middle].rstrip()} …", spec) <= max_lines:
            low = middle
        else:
            high = middle - 1
    prefix = text[:low]
    if " " in prefix:
        prefix = prefix[: prefix.rfind(" ")]
    clipped = f"{prefix.rstrip()} …" if prefix.strip() else ""
    return clipped, lines_of(clipped, spec)
