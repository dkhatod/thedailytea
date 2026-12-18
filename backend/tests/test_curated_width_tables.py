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

#: The fallback chain's last resort: the reader's system emoji and CJK faces.
WIDE = "wide"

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


def file_tables() -> dict[str, dict]:
    """The tables that measure a shipped font file, which the tests below can bind.
    The other kind states a convention instead (`table.Cut.spans`): the reader's system
    emoji and CJK faces are not shipped, so no file exists to hash or to read advances
    from, and the table says one em per base character. Its own invariants are below.
    """
    return {cut: table for cut, table in tables().items() if table.get("sha256")}


def test_every_cut_the_style_names_has_a_table_and_no_others() -> None:
    """One table per cut the style draws, plus the fallback chains' own last resort."""
    style = load_style()
    committed = tables()
    assert set(style.fonts) <= set(committed), "a cut the style draws has no table"
    for cut, font in style.fonts.items():
        assert committed[cut]["cut"] == cut
        assert committed[cut]["source"] == font.file
    # A table beyond the style's cuts is a conventions table the chain ends at. Anything
    # else is a stale table for a cut the style dropped, and it would be measured by nobody.
    extras = set(committed) - set(style.fonts)
    conventions = {cut for cut, table in committed.items() if not table.get("sha256")}
    named = {table["fallback"] for table in committed.values() if table.get("fallback")}
    assert extras == conventions
    assert conventions <= named | {WIDE}


def test_each_table_binds_the_file_the_reader_loads() -> None:
    """The sha256 names one woff2, so an edit to either shows up here."""
    for cut, table in file_tables().items():
        font_file = FONTS / table["source"]
        assert font_file.is_file(), f"cut {cut} names the missing file {font_file.name}"
        digest = hashlib.sha256(font_file.read_bytes()).hexdigest()
        assert digest == table["sha256"], f"cut {cut}: the table does not describe this file"


def test_a_conventions_table_names_no_file_and_states_a_sha256_only_to_claim_one() -> None:
    """A table with no sha256 is a convention, so its source says so in words.
    `table.py` reads a table with neither advances-from-a-file nor ranges as malformed;
    this is the other half: no file, and the source names the convention."""
    for cut, table in tables().items():
        if table.get("sha256"):
            continue
        assert cut == WIDE or table.get("fallback"), f"cut {cut} is a convention nobody reads"
        assert table["source"].startswith("no file"), f"cut {cut} claims a file it has no hash for"
        assert table["ranges"], f"cut {cut} states no ranges, so it measures nothing"


def test_a_conventions_table_states_one_em_per_base_character() -> None:
    """Every run is one em wide or takes no room: an emoji is an em, a joiner is nothing.
    Under-measuring would draw past the column, which no page kit rule allows.
    """
    for cut, table in tables().items():
        if table.get("sha256"):
            continue
        for first, last, advance in table["ranges"]:
            assert advance in (0, table["upem"]), f"cut {cut}: {first}-{last} takes {advance}"


def test_the_conventions_table_measures_an_emoji_and_a_cjk_ideograph() -> None:
    """The two scripts the fallback exists for: a title with a bell, a title in Japanese."""
    wide = tables()[WIDE]
    runs = [(first, last, advance) for first, last, advance in wide["ranges"]]
    for codepoint in (0x1F514, 0x6771, 0x3042):
        run = next((run for run in runs if run[0] <= codepoint <= run[1]), None)
        assert run is not None, f"U+{codepoint:04X} has no run in the {WIDE} table"
        assert run[2] == wide["upem"], f"U+{codepoint:04X} is not one em wide"


#: The kana a Japanese title sets: the gojuon in both scripts. A cut whose id names the
#: `kana` coverage (`typeset/glyph_coverage.py`) is the native title's face, so its alphabet is
#: printable ASCII and these kana — never the curls and accents of an English sentence.
GOJUON = (
    "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん"
    + (
        "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン"
    )
)
KANA_CHARACTERS = "".join(chr(cp) for cp in range(0x20, 0x7F)) + GOJUON


def test_each_table_covers_what_the_paper_prints() -> None:
    """A character with no advance would be measured as zero, not printed.

    The alphabet is the cut's own: a `latin` cut sets every character the page kit prints,
    and a `-kana-` cut (the native title's face, `typeset/glyph_coverage.py`) sets printable
    ASCII and the gojuon. The letters an English page prints must be in the house and the
    movement's latin cuts, which the first branch holds every one of them to.
    """
    for cut, table in file_tables().items():
        wanted = KANA_CHARACTERS if "-kana-" in cut else PAPER_CHARACTERS
        advances = table["advances"]
        missing = [ch for ch in wanted if str(ord(ch)) not in advances]
        assert not missing, f"cut {cut} cannot be measured for {missing}"


def test_advances_are_font_units_not_thousandths_of_an_em() -> None:
    """A space is about a fifth of an em in every face; in thousandths it would be half.

    The band is measured, not guessed: the nine cuts state a space of 0.164 em (the
    masthead cut at opsz 96) to 0.258 em (the mincho's ideographic cell), and the em
    itself is the font's own — 2000 units for the house faces, 1000 for Archivo Narrow
    and Shippori Mincho. A table divided by a thousand sits at 0.10-0.13 and fails the
    floor, which is the drift this test exists for.
    """
    for cut, table in file_tables().items():
        upem = table["upem"]
        space = table["advances"]["32"]
        assert upem >= 1000, f"cut {cut} states no whole em in font units"
        assert upem / 8 < space < upem / 3, (
            f"cut {cut}: a space of {space}/{upem} units is not a font-unit advance"
        )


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
