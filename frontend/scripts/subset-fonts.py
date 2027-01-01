#!/usr/bin/env python3
"""Subset the @fontsource web fonts to what the site actually renders, and split
each into a small preloaded `core` plus on-demand `ext` halves. Run by hand (this
is deliberately NOT part of the build):

    cd frontend
    npm install                       # the fonts come from @fontsource in node_modules
    uv run --with fonttools --with brotli python scripts/subset-fonts.py

Writes the subset .woff2 files and a matching `fonts.css` into
`static/fonts/subset/`. Both are committed.

WHEN TO RERUN
- The set of imported weights/styles changes (grep src/ for '@fontsource').
- The character budget changes (the CORE / EXT unicode ranges below).
- The layout-feature keep-list changes.
- @fontsource is bumped to a new version.

Design
------
Per (font, weight, style) three disjoint halves are written, each subset from a
single @fontsource instance so its WOFF2 glyf compresses well:

  core      ASCII + the punctuation most pages use (curly quotes, dashes,
            ellipsis). Small; preloaded in app.html.
  ext-latin1  Latin-1 (U+00A0-00FF) + the remaining General Punctuation + the
            few @fontsource extras. On-demand, via unicode-range.
  ext-latina  Latin Extended-A (U+0100-02AF). On-demand, via unicode-range.
            (omitted when the @fontsource package ships no `latin-ext` file)

Why not one combined extended file? Merging the `latin` and `latin-ext`
instances and re-emitting a single WOFF2 inflates the glyf ~2.75x (fonttools'
merge produces a glyph order the WOFF2 glyf transform compresses poorly).
Splitting the extended into the two source subsets avoids that while keeping the
preloaded core small. core + ext-latin1 == the original `latin` face; ext-latina
== the original `latin-ext` face — so nothing the site can draw today is lost.

Rendering notes preserved on purpose:
- `font-display: swap` and the fallback stacks are unchanged.
- U+2010 (HYPHEN) is deliberately NOT added: the current @fontsource faces lack
  it, so `hyphens: auto` today hyphenates with U+002D (ASCII, in core). Adding
  U+2010 would change the hyphen glyph, so we keep U+002D.
- CJK is left to system fonts (the sources ship no CJK; fallback stacks cover it).
"""

from __future__ import annotations

import os
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = os.path.abspath(__file__)
FRONTEND = os.path.dirname(os.path.dirname(HERE))
FS = os.path.join(FRONTEND, "node_modules", "@fontsource")
OUT = os.path.join(FRONTEND, "static", "fonts", "subset")

# font-slug -> (font-family the app uses, [(weight, style), ...])
FONTS = {
    "source-serif-4": (
        "Source Serif 4",
        [(400, "normal"), (400, "italic"), (600, "normal"), (700, "normal")],
    ),
    "playfair-display": (
        "TDT Playfair",
        [
            (400, "normal"),
            (600, "normal"),
            (700, "normal"),
            (800, "normal"),
            (900, "normal"),
            (400, "italic"),
        ],
    ),
    "inter": ("Inter", [(400, "normal"), (500, "normal"), (600, "normal"), (700, "normal")]),
    "caveat": ("Caveat", [(500, "normal"), (600, "normal")]),
    "unifrakturmaguntia": ("TDT Maguntia", [(400, "normal")]),
}

RFN_RENAME = {
    "playfair-display": ("Playfair Display", "PlayfairDisplay", "TDT Playfair", "TDTPlayfair"),
    "unifrakturmaguntia": (
        "UnifrakturMaguntia",
        "UnifrakturMaguntia",
        "TDT Maguntia",
        "TDTMaguntia",
    ),
}

# Keep these layout features; everything else is dropped by the subsetter.
KEEP_FEATURES = ["ccmp", "liga", "clig", "calt", "rlig", "kern", "mark", "mkmk", "tnum"]

CORE_PUNCT = {0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026}
CORE_UNICODES = list(range(0x0020, 0x007F + 1)) + list(CORE_PUNCT)
EXT_LATIN1 = (
    list(range(0x00A0, 0x0100))
    + [c for c in range(0x2000, 0x2070) if c not in CORE_PUNCT]
    + [0x20AC, 0x2122, 0x2190, 0x2191, 0x2192, 0x2193, 0x2212]
)
EXT_LATINA = list(range(0x0100, 0x02B0))


def _src(slug, weight, style):
    base = os.path.join(FS, slug, "files", f"{slug}")
    latin = f"{base}-latin-{weight}-{style}.woff2"
    if not os.path.exists(latin):
        return None, None
    latx = f"{base}-latin-ext-{weight}-{style}.woff2"
    return latin, latx if os.path.exists(latx) else None


def _range_from_cmap(cmap):
    cps = sorted(cmap)
    if not cps:
        return ""
    runs = []
    start = prev = cps[0]
    for c in cps[1:]:
        if c == prev + 1:
            prev = c
            continue
        runs.append((start, prev))
        start = prev = c
    runs.append((start, prev))
    return ",".join(f"U+{s:04X}" if s == e else f"U+{s:04X}-{e:04X}" for s, e in runs)


def _rename(font, rename):
    old_display, old_postscript, new_display, new_postscript = rename
    name = font["name"]
    for record in name.names:
        if record.nameID not in (1, 3, 4, 6, 16, 17, 18, 21, 22):
            continue
        text = record.toUnicode()
        if record.nameID == 6:
            text = text.replace(old_postscript, new_postscript)
        else:
            text = text.replace(old_display, new_display).replace(old_postscript, new_postscript)
        record.string = text


def _subset(src, unicodes, out_path, rename=None):
    font = TTFont(src)
    if rename:
        _rename(font, rename)
    opts = subset.Options()
    if rename:
        opts.name_IDs = ["*"]
        opts.name_languages = ["*"]
    opts.flavor = "woff2"
    opts.drop_hinting = True
    opts.layout_features = KEEP_FEATURES
    opts.notdef_outline = True
    opts.recalc_bounds = True
    sub = subset.Subsetter(opts)
    sub.populate(unicodes=unicodes)
    sub.subset(font)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    font.save(out_path)
    return TTFont(out_path, lazy=True).getBestCmap()


def main():
    if not os.path.isdir(FS):
        sys.exit("node_modules/@fontsource not found — run `npm install` first.")
    os.makedirs(OUT, exist_ok=True)
    rules = []
    total = 0
    for slug, (family, weights) in FONTS.items():
        rename = RFN_RENAME.get(slug)
        for weight, style in weights:
            latin, latx = _src(slug, weight, style)
            if latin is None:
                print(f"  ! {slug} {weight}/{style}: no latin source, skipped")
                continue
            style_val = "italic" if style == "italic" else "normal"
            halves = []
            candidates = [
                ("core", latin, CORE_UNICODES),
                ("ext-latin1", latin, EXT_LATIN1),
            ]
            if latx:
                candidates.append(("ext-latina", latx, EXT_LATINA))
            for tag, src, unicodes in candidates:
                path = os.path.join(OUT, slug, f"{weight}-{style}-{tag}.woff2")
                cmap = _subset(src, unicodes, path, rename)
                ur = _range_from_cmap(cmap)
                size = os.path.getsize(path)
                total += size
                halves.append((tag, size, len(cmap), ur))
                src_href = f"/fonts/subset/{slug}/{weight}-{style}-{tag}.woff2"
                rules.append(
                    f"/* {slug} {weight} {style} {tag} ({size}B, {len(cmap)} glyphs) */\n"
                    f"@font-face {{\n"
                    f"  font-family: '{family}';\n"
                    f"  font-style: {style_val};\n"
                    f"  font-weight: {weight};\n"
                    f"  font-display: swap;\n"
                    f"  src: url('{src_href}') format('woff2');\n"
                    f"  unicode-range: {ur};\n"
                    f"}}"
                )
            parts = "  ".join(f"{t}={s}B/{g}g" for (t, s, g, _ur) in halves)
            print(f"  {slug:20s} {weight}/{style:6s} {parts}")
    css_dir = os.path.join(FRONTEND, "src", "lib", "fonts")
    os.makedirs(css_dir, exist_ok=True)
    css_path = os.path.join(css_dir, "fonts.css")
    with open(css_path, "w") as f:
        f.write("\n\n".join(rules) + "\n")
    print(f"\nWrote {css_path}")
    print(f"total subset bytes: {total} ({total // 1024}KB)")


if __name__ == "__main__":
    main()
