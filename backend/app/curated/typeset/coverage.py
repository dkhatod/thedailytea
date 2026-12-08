"""The codepoint sets a cut is drawn for, as data.

A cut ships the characters a title, a numeral or a body needs, and no others: a CJK face
cut to Latin is a title that falls through to the platform's own face at the first kanji
(the seam `docs/art-direction.md` §8 refuses). Two sets are named today:

- **`latin`**: Google's `latin` and `latin-ext` ranges, unioned, read off the CDN's
  `css2?family=…` stylesheet (15 November 2026). One file carries both.
- **`kana`**: Japanese punctuation, the two kana blocks, half-width forms and ASCII. A
  kanji is deliberately outside it; an edition's own kanji are cut per edition
  (`app.curated.typeset.native_face`).

The ranges live here, in the backend, because two callers need the same answer:
`scripts/instance_curated_fonts.py` cuts the faces to them, and the per-edition native
face must know which characters the shipped kana cut already draws.
"""

from __future__ import annotations

from typing import Literal

#: The coverage names a face row states.
Coverage = Literal["latin", "kana"]

#: Google's `latin` and `latin-ext` ranges, unioned.
LATIN_RANGES: list[tuple[int, int]] = [
    (0x0000, 0x00FF),
    (0x0100, 0x02BA),
    (0x02BB, 0x02C5),
    (0x02C6, 0x02CC),
    (0x02CE, 0x02D7),
    (0x02DA, 0x02DC),
    (0x02DD, 0x02FF),
    (0x0304, 0x0304),
    (0x0308, 0x0308),
    (0x0329, 0x0329),
    (0x0131, 0x0131),
    (0x0152, 0x0153),
    (0x1D00, 0x1DBF),
    (0x1E00, 0x1E9F),
    (0x1EF2, 0x1EFF),
    (0x2000, 0x206F),
    (0x2020, 0x2021),
    (0x20A0, 0x20AB),
    (0x20AD, 0x20C4),
    (0x2113, 0x2113),
    (0x2122, 0x2122),
    (0x2191, 0x2191),
    (0x2193, 0x2193),
    (0x2212, 0x2212),
    (0x2215, 0x2215),
    (0x2C60, 0x2C7F),
    (0xA720, 0xA7FF),
    (0xFEFF, 0xFEFF),
    (0xFFFD, 0xFFFD),
]

#: Japanese punctuation, the two kana blocks, half-width forms and ASCII.
KANA_RANGES: list[tuple[int, int]] = [
    (0x0020, 0x007E),
    (0x3000, 0x303F),
    (0x3040, 0x309F),
    (0x30A0, 0x30FF),
    (0xFF00, 0xFF60),
    (0xFFE0, 0xFFE6),
]

#: The ranges each coverage names, so a caller reads a set and not a name.
RANGES: dict[str, list[tuple[int, int]]] = {"latin": LATIN_RANGES, "kana": KANA_RANGES}


def codepoints(coverage: str = "latin") -> set[int]:
    """Every codepoint a cut's coverage states."""
    out: set[int] = set()
    for low, high in RANGES.get(coverage, LATIN_RANGES):
        out.update(range(low, high + 1))
    return out


__all__ = ["KANA_RANGES", "LATIN_RANGES", "RANGES", "Coverage", "codepoints"]
