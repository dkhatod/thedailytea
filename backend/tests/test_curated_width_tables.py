"""The width tables the composer measures with, and the files they claim to describe.

Plan §2.6: the server's line count is only the reader's when both use the same file.
So a table is not allowed to be a description of a font — it is bound to one file by
its sha256, and the paper's own alphabet must be in it. The generator is
`scripts/instance_curated_fonts.py`; these tests are what stops the two drifting.

The format assertions are not decoration: a table in thousandths of an em measures
every line at half the right width on these faces (upem 2000), which is the drift the
scout measured at 0.6-0.7 px per title line before it compounds.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.curated.styles import load_style

#: The tables, beside the typeset module that reads them.
TABLES = Path(__file__).parents[1] / "app" / "curated" / "typeset" / "metrics"

#: The files the reader loads, which the tables must describe.
FONTS = Path(__file__).parents[2] / "frontend" / "static" / "fonts" / "curated"

#: Everything the paper prints: ASCII, the curls and dashes of the page kit (§4), the
#: ellipsis, and the latin-ext accents a real title can carry. The euro is NOT here:
#: neither face has a U+20AC glyph, so a euro in a measured role falls back to another
#: face and the reader draws what the table did not measure. A style must not print one.
#: Printable ASCII, then the curls, dashes and ellipsis, then the latin-ext letters a
#: real title carries (e acute, c cedilla, o slash, ae, oe, sharp s).
PAPER_CHARACTERS = "".join(
    chr(cp)
    for cp in [
        *range(0x20, 0x7F),
        0x2019,
        0x2018,
        0x201C,
        0x201D,
        0x2013,
        0x2014,
        0x2026,
        0xE9,
        0xE8,
        0xEA,
        0xEB,
        0xE0,
        0xE2,
        0xE7,
        0xEE,
        0xEF,
        0xF4,
        0xFB,
        0xF9,
        0xFC,
        0xF1,
        0xF8,
        0xE5,
        0xE6,
        0x153,
        0xDF,
    ]
)


def tables() -> dict[str, dict]:
    """Every committed table, by cut id."""
    return {path.stem: json.loads(path.read_text()) for path in sorted(TABLES.glob("*.json"))}


def test_every_cut_the_style_names_has_a_table_and_no_others() -> None:
    """One table per cut, no stale table for a cut the style dropped."""
    style = load_style()
    committed = tables()
    assert set(committed) == set(style.fonts)
    for cut, font in style.fonts.items():
        assert committed[cut]["cut"] == cut
        assert committed[cut]["source"] == font.file


def test_each_table_binds_the_file_the_reader_loads() -> None:
    """The sha256 names one woff2, so an edit to either shows up here."""
    for cut, table in tables().items():
        font_file = FONTS / table["source"]
        assert font_file.is_file(), f"cut {cut} names the missing file {font_file.name}"
        digest = hashlib.sha256(font_file.read_bytes()).hexdigest()
        assert digest == table["sha256"], f"cut {cut}: the table does not describe this file"


def test_each_table_covers_what_the_paper_prints() -> None:
    """A character with no advance would be measured as zero, not printed."""
    for cut, table in tables().items():
        advances = table["advances"]
        missing = [ch for ch in PAPER_CHARACTERS if str(ord(ch)) not in advances]
        assert not missing, f"cut {cut} cannot be measured for {missing}"


def test_advances_are_font_units_not_thousandths_of_an_em() -> None:
    """A space is a fifth of an em in both faces; in thousandths it would be half that."""
    for cut, table in tables().items():
        upem = table["upem"]
        assert upem == 2000, f"cut {cut} has an unexpected upem"
        assert table["advances"]["32"] > upem / 8, f"cut {cut} is not in font units"


def test_the_masthead_cut_is_the_tighter_optical_size() -> None:
    """Opsz 96 is narrower per em than opsz 44 — the property step 1 depends on.

    The scout measured the whole curve: a title cut drawn at 96 px is 23 % wider than
    the size the masthead was approved at. If these two files were made at the same
    optical size, this test fails and the masthead would show it on the contact sheet.
    """
    committed = tables()

    def mean_lowercase(cut: str) -> float:
        table = committed[cut]
        values = [
            table["advances"][str(cp)] for cp in range(0x61, 0x7B) if str(cp) in table["advances"]
        ]
        return sum(values) / len(values) / table["upem"]

    assert mean_lowercase("fraunces-600-opsz96") < mean_lowercase("fraunces-600-opsz44")
