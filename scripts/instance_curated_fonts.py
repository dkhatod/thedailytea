#!/usr/bin/env python3
"""Make the curated edition's font cuts, and the width table each cut is measured with.

The composer breaks every line on the server and the reader draws those lines
(docs/archive/curated-edition-implementation-plan-2026-11.md §2.1). That only holds if the server
measures the same file the reader draws (§2.6), so each cut and its table are made
together here, from one instance of the variable font, and the table records the
woff2's sha256 so a later edit to either cannot pass unseen.

The six cuts are the fixed interface of step 1 (DK0370): Fraunces at the titles'
optical size (44) and at the masthead's (96), Newsreader at text size (16). Opsz is
baked in — the reader sets `font-optical-sizing: none` and no variation settings — and
the instancing is measured: `harness-local/agent-workflow/scratch/dk0370/font-cuts.md`.

Run by hand (deliberately NOT part of the build; fontTools is not a project dependency):

    uv run python scripts/instance_curated_fonts.py

A BUILD STEP (`FACES_WRITE=1 make faces-check`), not a hand run: `make faces-check` proves the
committed files are the ones `styles/magazine/faces.json` states (`bytes` and `sha256`), and
`verify-fast` runs it. Rebuild when
- A cut id, weight, style or optical size changes (the fixed interface changes).
- The upstream variable font is updated (Google Fonts `main`; a new version is a new look).

Input is the variable font from the google/fonts repository, over the network, once.
Output is committed: the woff2 files and their tables. Advances are stored in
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
sys.path.insert(0, str(ROOT / "backend"))

from app.curated.typeset import glyph_coverage as coverage_sets  # noqa: E402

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

#: The coverage a cut is subset to (`app.curated.typeset.glyph_coverage`). `latin` is Google's
#: `latin` and `latin-ext` ranges; `kana` is the kana, the Japanese punctuation and ASCII,
#: which is what a Japanese title's *kana* needs. A kanji is not in it: the edition's own
#: kanji are cut per edition (`app.curated.typeset.native_face`), because a title in two
#: hands shows a seam (evidence/foundations/EXIT-F1.md).
COVERAGE = {"latin", "kana"}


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
    sub.populate(unicodes=coverage_sets.codepoints(coverage))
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


def check() -> int:
    """Prove the committed cuts are the files the style's own rows state."""
    from app.curated.styles import load_style

    style = load_style()
    problems: list[str] = []
    for cut, *_rest in CUTS:
        row = style.fonts.get(cut)
        if row is None:
            problems.append(f"{cut}: no row in styles/magazine/faces.json")
            continue
        path = OUT_FONTS / row.file
        if not path.exists():
            problems.append(f"{cut}: {path.relative_to(ROOT)} is missing")
            continue
        data = path.read_bytes()
        if len(data) != row.bytes:
            problems.append(f"{cut}: {len(data):,} bytes on disk, {row.bytes:,} in the row")
        if not row.sha256:
            problems.append(f"{cut}: the row states no sha256")
        elif hashlib.sha256(data).hexdigest() != row.sha256:
            problems.append(f"{cut}: the file is not the one the row's sha256 names")
    for problem in problems:
        print(problem)
    print(f"{len(CUTS) - len(problems)}/{len(CUTS)} cuts match their rows")
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    """Check the committed cuts, or make the ones named, or all of them when none is named."""
    if "--check" in argv:
        return check()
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
        # The face's cap height, from the file's OS/2 table: a drop cap is sized by this
        # metric, so it is read once here and stated in the table (NR1d item 0b).
        cap_height = getattr(shipped["OS/2"], "sCapHeight", None)
        table = {
            "cut": cut,
            "upem": upem,
            "advances": {str(cp): units for cp, units in sorted(advances.items())},
            "source": woff2.name,
            "sha256": digest,
            **({"cap_height": int(cap_height)} if cap_height is not None else {}),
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
