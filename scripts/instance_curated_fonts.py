#!/usr/bin/env python3
"""Make the curated edition's font cuts, and the width table each cut is measured with.

The composer breaks every line on the server and the reader draws those lines
(docs/curated-edition-implementation-plan.md §2.1). That only holds if the server
measures the same file the reader draws (§2.6), so each cut and its table are made
together here, from one instance of the variable font, and the table records the
woff2's sha256 so a later edit to either cannot pass unseen.

The six cuts are the fixed interface of step 1 (DK0370): Fraunces at the titles'
optical size (44) and at the masthead's (96), Newsreader at text size (16). Opsz is
baked in — the reader sets `font-optical-sizing: none` and no variation settings — and
the instancing is measured: `harness-local/agent-workflow/evidence/dk0370/font-cuts.md`.

Run by hand (deliberately NOT part of the build; fontTools is not a project dependency):

    uv run python scripts/instance_curated_fonts.py

WHEN TO RERUN
- A cut id, weight, style or optical size changes (the fixed interface changes).
- The upstream variable font is updated (Google Fonts `main`; a new version is a new look).

Input is the variable font from the google/fonts repository, over the network, once.
Output is committed: the six woff2 files and the six tables. Advances are stored in
FONT UNITS, not thousandths of an em: the scout measured that rounding at 0.6-0.7 px
on a 52-character title line, which is most of step 1's one-pixel budget.

The codepoint set is the union of Google's `latin` and `latin-ext` ranges, so one file
per cut carries both (the interface allows it). Nothing outside those ranges is
measured; a style that draws such a character has no table entry for it.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
OUT_FONTS = ROOT / "frontend" / "static" / "fonts" / "curated"
OUT_TABLES = ROOT / "backend" / "app" / "curated" / "typeset" / "metrics"

GOOGLE = "https://raw.githubusercontent.com/google/fonts/main/ofl"

#: family -> (upright variable font, italic variable font). Both are the full
#: variable fonts; the axes not named by a cut are pinned at their default. A family
#: with one file states it twice: a static cut has no axis to pin.
SOURCE_URLS = {
    "fraunces": (
        f"{GOOGLE}/fraunces/Fraunces%5BSOFT%2CWONK%2Copsz%2Cwght%5D.ttf",
        f"{GOOGLE}/fraunces/Fraunces-Italic%5BSOFT%2CWONK%2Copsz%2Cwght%5D.ttf",
    ),
    "newsreader": (
        f"{GOOGLE}/newsreader/Newsreader%5Bopsz%2Cwght%5D.ttf",
        f"{GOOGLE}/newsreader/Newsreader-Italic%5Bopsz%2Cwght%5D.ttf",
    ),
    "archivo-narrow": (f"{GOOGLE}/archivonarrow/ArchivoNarrow%5Bwght%5D.ttf", None),
    "shippori-mincho": (f"{GOOGLE}/shipporimincho/ShipporiMincho-Regular.ttf", None),
}

#: The coverage a cut is subset to. `latin` is Google's `latin` and `latin-ext` ranges;
#: `kana` is the kana, the Japanese punctuation and ASCII, which is what a Japanese
#: title's *kana* needs. A kanji is not in it: the JIS X 0208 set measures 2.6 MB as one
#: file (evidence/foundations/EXIT-F1.md), so a movement that prints kanji needs the
#: split-by-`unicode-range` or per-edition subset that lane owns.
COVERAGE = {"latin", "kana"}

#: (cut id, family, weight, style, optical size, coverage). The cut id names the coverage
#: when it is not latin, so a designer reads the face's reach off the row's own name.
CUTS: list[tuple[str, str, int, str, float | None, str]] = [
    ("fraunces-400-opsz44", "fraunces", 400, "normal", 44, "latin"),
    ("fraunces-600-opsz44", "fraunces", 600, "normal", 44, "latin"),
    ("fraunces-600-opsz96", "fraunces", 600, "normal", 96, "latin"),
    ("newsreader-400-opsz16", "newsreader", 400, "normal", 16, "latin"),
    ("newsreader-600-opsz16", "newsreader", 600, "normal", 16, "latin"),
    ("newsreader-400i-opsz16", "newsreader", 400, "italic", 16, "latin"),
    # The Watching movement's own faces (art-direction §8: a movement brings its
    # display faces). Archivo Narrow sets a title, a numeral and a billing block.
    ("archivo-narrow-400", "archivo-narrow", 400, "normal", None, "latin"),
    ("archivo-narrow-600", "archivo-narrow", 600, "normal", None, "latin"),
    # The native Japanese title's Mincho, cut to the kana it can draw today.
    ("shippori-mincho-kana-400", "shippori-mincho", 400, "normal", None, "kana"),
]

#: Google's `latin` and `latin-ext` unicode ranges, unioned (read off the CDN's
#: `css2?family=…` stylesheet, 15 November 2026). One file carries both.
LATIN_RANGES = [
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

#: The `kana` coverage: Japanese punctuation, the two kana blocks, half-width forms and
#: ASCII. A kanji is deliberately outside it (see `COVERAGE`).
KANA_RANGES = [
    (0x0020, 0x007E),
    (0x3000, 0x303F),
    (0x3040, 0x309F),
    (0x30A0, 0x30FF),
    (0xFF00, 0xFF60),
    (0xFFE0, 0xFFE6),
]


def codepoints(coverage: str = "latin") -> set[int]:
    """Every codepoint a cut's coverage states."""
    if coverage == "kana":
        out: set[int] = set()
        for low, high in KANA_RANGES:
            out.update(range(low, high + 1))
        return out
    out = set()
    for low, high in LATIN_RANGES:
        out.update(range(low, high + 1))
    return out


def fetch(url: str, cache: Path) -> Path:
    """Download a source file once per run."""
    name = url.rsplit("/", 1)[-1]
    path = cache / name
    if not path.exists():
        print(f"  fetching {name}")
        with urllib.request.urlopen(url) as response:  # noqa: S310 - a fixed https URL
            path.write_bytes(response.read())
    return path


def instance(source: Path, weight: int, opsz: float | None) -> TTFont:
    """Pin every axis: the cut is static, so the reader has nothing to interpolate."""
    font = TTFont(source)
    if "fvar" not in font:
        return font  # a static family: the file already is the instance
    location = {}
    for axis in font["fvar"].axes:
        pinned: dict[str, float] = {"wght": float(weight)}
        if opsz is not None:
            pinned["opsz"] = opsz
        location[axis.axisTag] = pinned.get(axis.axisTag, axis.defaultValue)
    static = instancer.instantiateVariableFont(font, location, inplace=False, optimize=True)
    static.flavor = None
    return static


def subset(font: TTFont, coverage: str = "latin") -> TTFont:
    """Cut the face down to its coverage, keeping every layout feature it has.

    Features are kept whole (`*`) so the reader's drawing matches the source: the
    reader turns ligatures off and kerning on, and the table carries no kerning at all.
    """
    # Keyword form: fontTools accepts "*" for every id, which its attribute types omit.
    options = Options(
        layout_features=["*"],
        name_IDs=["*"],
        name_legacy=True,
        name_languages=["*"],
        notdef_outline=True,
        recalc_bounds=True,
    )
    sub = Subsetter(options=options)
    sub.populate(unicodes=codepoints(coverage))
    sub.subset(font)
    return font


def advance_table(font: TTFont) -> tuple[int, dict[int, int]]:
    """Every printable codepoint's advance, in font units, from the face's own tables."""
    head: Any = font["head"]  # fontTools tables carry their fields dynamically
    upem = int(head.unitsPerEm)
    cmap = font.getBestCmap()
    if cmap is None:
        raise SystemExit("the face has no Unicode cmap")
    hmtx = font["hmtx"]
    advances: dict[int, int] = {}
    for codepoint, glyph in cmap.items():
        if codepoint < 0x20 or codepoint == 0x7F:
            continue
        advances[codepoint] = hmtx[glyph][0]
    return upem, advances


def main(argv: list[str]) -> int:
    """Make the cuts named on the command line, or all of them when none is named."""
    wanted = set(argv) or {cut for cut, *_ in CUTS}
    unknown = wanted - {cut for cut, *_ in CUTS}
    if unknown:
        raise SystemExit(f"no such cut: {', '.join(sorted(unknown))}")
    OUT_FONTS.mkdir(parents=True, exist_ok=True)
    OUT_TABLES.mkdir(parents=True, exist_ok=True)
    cache = Path(tempfile.gettempdir()) / "curated-font-sources"
    cache.mkdir(parents=True, exist_ok=True)
    sources: dict[tuple[str, str], Path] = {}
    made = 0
    for cut, family, weight, style, opsz, coverage in CUTS:
        if cut not in wanted:
            continue
        if (family, style) not in sources:
            upright, italic = SOURCE_URLS[family]
            source = italic if style == "italic" else upright
            if source is None:
                raise SystemExit(f"{family} ships no {style} source")
            sources[(family, style)] = fetch(source, cache)
        print(f"{cut}")
        font = subset(instance(sources[(family, style)], weight, opsz), coverage)
        buffer = io.BytesIO()
        font.flavor = "woff2"
        font.save(buffer)
        data = buffer.getvalue()
        woff2 = OUT_FONTS / f"{cut}.woff2"
        woff2.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()

        # Read the advances back out of the file that ships, not the object in memory:
        # the table describes this file or it describes nothing.
        shipped = TTFont(io.BytesIO(data))
        upem, advances = advance_table(shipped)
        table = {
            "cut": cut,
            "upem": upem,
            "advances": {str(cp): units for cp, units in sorted(advances.items())},
            "source": woff2.name,
            "sha256": digest,
        }
        target = OUT_TABLES / f"{cut}.json"
        target.write_text(json.dumps(table, separators=(",", ":")) + "\n")
        print(
            f"  {woff2.relative_to(ROOT)}: {len(data) / 1024:.1f} KB, upem {upem}, "
            f"{len(advances)} codepoints, sha256 {digest[:12]}…"
        )
        made += 1
    print(f"wrote {made} cuts and {made} tables")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
