"""Labels and sheets for evidence plates: ASCII-safe text, one header, one measured row.

Pillow's default font carries no em dash, so a label written with one renders as a
missing-glyph box (two exits shipped that before it was fixed). Every plate label goes through
`label`, which folds the typographic characters a report likes into ASCII a bitmap font can draw.

A plate is evidence, so it states its own measurement: `header` writes the title line, `row` writes
one picture's line under a rule. Nothing here draws a picture: the caller does that.
"""

from __future__ import annotations

import re
from typing import Any

#: The characters a writer reaches for and a bitmap font cannot draw, and their ASCII stand-ins.
_FOLDS = {
    "\u2014": " - ",  # em dash
    "\u2013": " - ",  # en dash
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2026": "...",
    "\u00b7": " | ",
    "\u00d7": "x",
    "\u00b0": " deg",
}


def label(text: str) -> str:
    """The same words in characters a bitmap font can draw."""
    folded = text
    for character, stand_in in _FOLDS.items():
        folded = folded.replace(character, stand_in)
    return re.sub(r"[^\x20-\x7e]", "?", folded)


def font(size: int = 15) -> Any:
    """Pillow's default font at a size, or the default when the Pillow is older than the size."""
    from PIL import ImageFont

    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # pragma: no cover - an older Pillow
        return ImageFont.load_default()


def header(draw: Any, text: str, *, x: int = 12, y: int = 10, size: int = 16) -> None:
    """One plate's title line, in ink, ASCII-safe."""
    draw.text((x, y), label(text), fill=(24, 26, 30), font=font(size))


def row(draw: Any, text: str, *, x: int, y: int, width: int, size: int = 13) -> None:
    """One picture's measured line under a hairline rule, ASCII-safe."""
    draw.line((x, y, x + width, y), fill=(210, 206, 198))
    draw.text((x, y + 4), label(text), fill=(96, 94, 90), font=font(size))
