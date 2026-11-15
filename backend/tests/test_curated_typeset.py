"""`app.curated.typeset`: the width table, the measure, the line breaker.

Decision 2.1 (plan §2.1) says the server sets every line and the reader draws it.
These tests pin the two facts that make that possible: a width is the sum of the
cut's advances scaled by the size, and a break never happens anywhere but at a
space or after a hard hyphen.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.typeset import (
    Cut,
    MetricsError,
    OversetError,
    break_lines,
    load_cut,
    width_px,
)

#: A stub cut: `a` is half an em, `b` a quarter, and the rest a fifth. Wide enough
#: to reason about by hand, and it never touches a font file.
ADVANCES = {ord("a"): 500, ord("b"): 250, ord(" "): 500, ord("-"): 250}
STUB = Cut(cut="stub-400", upem=1000, advances=ADVANCES, source="stub.woff2", sha256="0" * 64)


def _every_letter(text: str, advance: int = 500) -> Cut:
    """A cut that knows every letter of `text`, so only the layout can fail."""
    advances = {ord(ch): advance for ch in set(text)} | ADVANCES
    return Cut(cut="letters", upem=1000, advances=advances, source="stub.woff2", sha256="0" * 64)


def test_width_is_advances_times_size_over_upem() -> None:
    """§interface 4: `sum(advances) * size_px / upem`, in font units and no rounding."""
    assert width_px("ab", STUB, 100) == pytest.approx(75.0)
    assert width_px("aba", STUB, 20) == pytest.approx(25.0)


def test_a_codepoint_the_table_lacks_is_refused() -> None:
    """A missing advance is a typed error, never a silent zero: a silent zero hides
    the drift decision 2.1 exists to prevent."""
    with pytest.raises(MetricsError, match="z"):
        width_px("z", STUB, 15)


def test_a_line_breaks_at_a_space() -> None:
    """First fit: a word moves whole to the next line, and the space is not printed."""
    cut = _every_letter("aa aaa")
    lines = break_lines("aa aaa", cut, 10, 25)  # 'aa' is 10 px, 'aa aaa' is 30 px
    assert [line.text for line in lines] == ["aa", "aaa"]


def test_a_hard_hyphen_is_a_break_point() -> None:
    """Page kit §3: a line breaks at a space or after a hard hyphen, and nowhere else."""
    cut = _every_letter("well-known")
    lines = break_lines("well-known", cut, 10, 30)  # 5 px a letter: 'well-' is 25, the whole 50
    assert [line.text for line in lines] == ["well-", "known"]


def test_the_breaker_never_hyphenates_a_word_that_was_not_hyphenated() -> None:
    """No line is invented with a hyphen: the words rejoin to the text that was set."""
    cut = _every_letter("a extraordinary sentence")
    lines = break_lines("a extraordinary sentence", cut, 10, 80)
    assert all(not line.text.endswith("-") for line in lines)
    assert " ".join(line.text for line in lines) == "a extraordinary sentence"


def test_a_word_wider_than_the_measure_is_refused() -> None:
    """§interface 4: a refused input in step 1, not a silently cut line."""
    with pytest.raises(OversetError, match="aaaa"):
        break_lines("aaaa", STUB, 10, 10)


def test_every_line_fits_the_measure_and_holds_its_own_width() -> None:
    """The one property the reader depends on: a stored line is never wider than its box."""
    text = "aa aaa ab-aa aaaab aaaa"
    cut = _every_letter(text)
    for measure in range(30, 120, 7):
        for line in break_lines(text, cut, 10, measure):
            assert line.width_px <= measure
            assert line.width_px == pytest.approx(width_px(line.text, cut, 10))


def test_a_table_loads_by_cut_id_and_states_its_source(tmp_path: Path) -> None:
    """§interface 3: one JSON file per cut, font units, the em and the font it came from."""
    (tmp_path / "stub-400.json").write_text(
        json.dumps(
            {
                "cut": "stub-400",
                "upem": 2000,
                "advances": {"97": 1000},
                "source": "stub-400.woff2",
                "sha256": "1" * 64,
            }
        )
    )
    cut = load_cut("stub-400", tmp_path)
    assert (cut.upem, cut.advances[ord("a")], cut.source) == (2000, 1000, "stub-400.woff2")


def test_a_cut_with_no_table_is_refused(tmp_path: Path) -> None:
    """§2.6: a cut the style names and no table measures is an error, not a fallback."""
    with pytest.raises(MetricsError, match="missing-400"):
        load_cut("missing-400", tmp_path)


def test_the_committed_tables_measure_the_style_cuts() -> None:
    """The style's own metrics ids resolve from the committed directory (§2.6)."""
    from app.curated.styles import load_style

    style = load_style()
    for core, font in style.fonts.items():
        cut = load_cut(font.metrics_id)
        assert cut.cut == font.metrics_id, f"{core} loaded {cut.cut}"


# --- the fallback chain, and the error that names every uncovered character -------------
#
# The owner's rule (DK0370, 15:43): a character a cut's table lacks is never measured by
# guess. Typeset raises one typed error naming the characters and the cut. A table may
# name a fallback cut, whose table measures the characters the first does not have.

FALLBACK = Cut(
    cut="stub-fallback",
    upem=2000,
    advances={ord("€"): 1000, ord("a"): 500},
    source="stub-fallback.woff2",
    sha256="2" * 64,
)
WITH_FALLBACK = Cut(
    cut="stub-400",
    upem=1000,
    advances=ADVANCES,
    source="stub.woff2",
    sha256="0" * 64,
    fallback=FALLBACK,
)


def test_one_error_names_every_uncovered_character_and_the_cut() -> None:
    """Not the first missing character: all of them, and which cut lacked them."""
    with pytest.raises(MetricsError) as caught:
        width_px("€£", STUB, 15)
    message = str(caught.value)
    assert "€" in message and "£" in message and STUB.cut in message


def test_a_fallback_table_measures_the_character_the_first_lacks() -> None:
    """The chain: the first table that has the character measures it, in its own units."""
    # in the primary's units: the fallback's 1000 of 2000 em is 500 of the primary's 1000
    assert WITH_FALLBACK.advance("€") == pytest.approx(500.0)
    assert width_px("€a", WITH_FALLBACK, 10) == pytest.approx(10.0)  # 1000/2000 + 500/1000 em
    assert [line.text for line in break_lines("a €a", WITH_FALLBACK, 10, 15)] == ["a", "€a"]


def test_a_character_no_table_in_the_chain_has_is_refused() -> None:
    """A chain still refuses: it names the cut and the character nothing measured."""
    with pytest.raises(MetricsError, match="£"):
        width_px("£", WITH_FALLBACK, 10)


def test_a_table_names_its_fallback_and_the_loader_resolves_it(tmp_path: Path) -> None:
    """The fallback is data in the table, so one file decides both fonts (§2.6)."""
    (tmp_path / "first-400.json").write_text(
        json.dumps(
            {
                "cut": "first-400",
                "upem": 1000,
                "advances": {"97": 500},
                "source": "first-400.woff2",
                "sha256": "3" * 64,
                "fallback": "second-400",
            }
        )
    )
    (tmp_path / "second-400.json").write_text(
        json.dumps(
            {
                "cut": "second-400",
                "upem": 1000,
                "advances": {"8364": 600},
                "source": "second-400.woff2",
                "sha256": "4" * 64,
            }
        )
    )
    cut = load_cut("first-400", tmp_path)
    assert cut.fallback is not None and cut.fallback.cut == "second-400"
    assert width_px("€", cut, 10) == pytest.approx(6.0)


def test_a_fallback_that_names_a_missing_table_is_refused(tmp_path: Path) -> None:
    """A chain with a hole is a stylesheet waiting to draw in a face nobody measured."""
    (tmp_path / "first-400.json").write_text(
        json.dumps(
            {
                "cut": "first-400",
                "upem": 1000,
                "advances": {"97": 500},
                "source": "first-400.woff2",
                "sha256": "3" * 64,
                "fallback": "absent-400",
            }
        )
    )
    with pytest.raises(MetricsError, match="absent-400"):
        load_cut("first-400", tmp_path)


def test_a_fallback_loop_is_refused(tmp_path: Path) -> None:
    """Two tables that name each other would recurse for ever: refused when it loads."""
    for name, other in (("a-400", "b-400"), ("b-400", "a-400")):
        (tmp_path / f"{name}.json").write_text(
            json.dumps(
                {
                    "cut": name,
                    "upem": 1000,
                    "advances": {"97": 500},
                    "source": f"{name}.woff2",
                    "sha256": "5" * 64,
                    "fallback": other,
                }
            )
        )
    with pytest.raises(MetricsError, match="fallback"):
        load_cut("a-400", tmp_path)
