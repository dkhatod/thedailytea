"""`app.curated.typeset`: the width table, the measure, the line breaker.

Decision 2.1 (plan §2.1) says the server sets every line and the reader draws it.
These tests pin the two facts that make that possible: a width is the sum of the
cut's advances scaled by the size, and a break happens only where a browser breaks
one: at a space, after a hard hyphen, or after a dash (page kit §3). A piece still
wider than the measure is cut at the measure and the page records it, because a
real day may not be refused for one long word.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.contracts.common import Reason
from app.curated.typeset import (
    GLYPH_MISSING,
    WORD_CUT,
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


def test_a_character_the_face_lacks_is_substituted_not_refused() -> None:
    """A missing glyph must never refuse a paper: the line draws what the measure measured.

    U+21A9 (leftwards arrow with hook) is printable and outside every table: the breaker
    draws it as the substitution its table names, and the plan's text carries that, so the
    reader draws the same character the server measured (the owner's rule, 16 November).
    """
    cut = _every_letter("abcxy")
    lines = break_lines("a \u21a9 b", cut, 10, 100)
    assert "".join(line.text for line in lines) == "a <- b"


def test_the_missing_characters_are_recorded_once_per_text_with_their_codes() -> None:
    """One structured reason per text, with each codepoint's count — never the words."""
    cut = _every_letter("abcxy")
    found: list[Reason] = []
    break_lines("a \u21a9 \u21a9", cut, 10, 100, findings=found)
    assert [reason.code for reason in found] == [GLYPH_MISSING]
    assert found[0].params == {"U+21A9": 2}
    assert found[0].kind == "limit"


def test_a_decomposable_character_is_drawn_as_its_base() -> None:
    """NFKD first: a fullwidth `a` (U+FF41) draws and measures as the `a` the face has."""
    cut = _every_letter("abcxyfi")
    lines = break_lines("x \ufb01 y", cut, 10, 100)
    assert "".join(line.text for line in lines) == "x fi y"


def test_a_character_with_no_base_and_no_entry_draws_a_question_mark() -> None:
    """The last resort is the face's own `?`: measured at its width and drawn as it."""
    cut = _every_letter("abcxy?")
    found: list[Reason] = []
    lines = break_lines("a \u0378 b", cut, 10, 100, findings=found)
    assert "".join(line.text for line in lines) == "a ? b"
    assert found[0].params == {"U+0378": 1}


def test_a_covered_text_records_nothing_and_draws_as_written() -> None:
    """The common case must stay the common case: no reason, no change to the words."""
    cut = _every_letter("abc")
    found: list[Reason] = []
    lines = break_lines("a b c", cut, 10, 100, findings=found)
    assert found == []
    assert "".join(line.text for line in lines) == "a b c"


def test_width_is_advances_times_size_over_upem() -> None:
    """§interface 4: `sum(advances) * size_px / upem`, in font units and no rounding."""
    assert width_px("ab", STUB, 100) == pytest.approx(75.0)
    assert width_px("aba", STUB, 20) == pytest.approx(25.0)


def test_a_codepoint_the_table_lacks_is_set_at_one_em() -> None:
    """A missing advance is one em - a documented assumption, never a silent zero.

    The old policy refused the day; the owner's rule of 16 November is that a missing glyph
    may never refuse a paper, so the arithmetic states the assumption and `break_lines`
    substitutes a character the face can draw (see the substitution tests above).
    """
    assert width_px("z", STUB, 15) == pytest.approx(15.0)


def test_a_line_breaks_at_a_space() -> None:
    """First fit: a word moves whole to the next line, and the space is not printed."""
    cut = _every_letter("aa aaa")
    lines = break_lines("aa aaa", cut, 10, 25)  # 'aa' is 10 px, 'aa aaa' is 30 px
    assert [line.text for line in lines] == ["aa", "aaa"]


def test_a_hard_hyphen_is_a_break_point() -> None:
    """Page kit §3: a hard hyphen is a break point; the hyphen stays with the line before it."""
    cut = _every_letter("well-known")
    lines = break_lines("well-known", cut, 10, 30)  # 5 px a letter: 'well-' is 25, the whole 50
    assert [line.text for line in lines] == ["well-", "known"]


def test_the_breaker_never_hyphenates_a_word_that_was_not_hyphenated() -> None:
    """No line is invented with a hyphen: the words rejoin to the text that was set."""
    cut = _every_letter("a extraordinary sentence")
    lines = break_lines("a extraordinary sentence", cut, 10, 80)
    assert all(not line.text.endswith("-") for line in lines)
    assert " ".join(line.text for line in lines) == "a extraordinary sentence"


def test_a_line_may_break_after_an_em_dash() -> None:
    """A browser breaks after an em dash, so a title with one composes (the phone frame)."""
    cut = _every_letter("Saturday\u2014but")
    # 5 px a character: the whole title is 60, `Saturday\u2014` is 45.
    lines = break_lines("Saturday\u2014but", cut, 10, 50)
    assert [line.text for line in lines] == ["Saturday\u2014", "but"]


def test_a_line_may_break_after_an_en_dash() -> None:
    """The en dash is a break point too: UAX #14 class BA is a break after."""
    cut = _every_letter("a\u2013b")
    assert [line.text for line in break_lines("a\u2013b", cut, 10, 10)] == ["a\u2013", "b"]


def test_a_dash_is_not_a_space() -> None:
    """A break after a dash prints no space: the pieces rejoin to the text that was set."""
    cut = _every_letter("Saturday\u2014but")
    lines = break_lines("Saturday\u2014but", cut, 10, 50)
    assert "".join(line.text for line in lines) == "Saturday\u2014but"


def test_a_word_wider_than_the_measure_is_cut_and_recorded() -> None:
    """No real day is refused for one long word: the line is cut at the measure,
    and the page records the limit it crossed as a structured reason."""
    cut = _every_letter("abcdefgh")
    findings: list[Reason] = []
    lines = break_lines("abcdefgh", cut, 10, 20, findings=findings)
    assert [line.text for line in lines] == ["abcd", "efgh"]
    assert all(line.width_px <= 20 for line in lines)
    assert [finding.code for finding in findings] == [WORD_CUT]
    assert findings[0].kind == "limit"
    assert findings[0].params["measure_px"] == 20


def test_a_cut_word_keeps_every_character() -> None:
    """Cutting is not dropping: the word's own characters rejoin, in order.
    The one space missing is the one a break swallows before its next word (page kit §3)."""
    cut = _every_letter("abcdefgh")
    lines = break_lines("a abcdefgh b", cut, 10, 20)
    assert "".join(line.text for line in lines) == "a abcdefghb"
    assert "".join(line.text for line in lines).replace(" ", "") == "aabcdefghb"


def test_a_word_that_fits_is_still_carried_whole() -> None:
    """The cut-at-the-measure is the last resort, not the first: a word that fits moves."""
    cut = _every_letter("aa aaa")
    findings: list[Reason] = []
    lines = break_lines("aa aaa", cut, 10, 25, findings=findings)
    assert [line.text for line in lines] == ["aa", "aaa"]
    assert findings == []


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


def test_every_uncovered_character_is_named_in_the_one_reason_with_its_count() -> None:
    """Not the first missing character: all of them, each with its code and its count."""
    cut = _every_letter("ab")
    found: list[Reason] = []
    break_lines("€£ €", cut, 15, 100, findings=found)
    assert found[0].params == {"U+00A3": 1, "U+20AC": 2}


def test_a_fallback_table_measures_the_character_the_first_lacks() -> None:
    """The chain: the first table that has the character measures it, in its own units."""
    # in the primary's units: the fallback's 1000 of 2000 em is 500 of the primary's 1000
    assert WITH_FALLBACK.advance("€") == pytest.approx(500.0)
    assert width_px("€a", WITH_FALLBACK, 10) == pytest.approx(10.0)  # 1000/2000 + 500/1000 em
    assert [line.text for line in break_lines("a €a", WITH_FALLBACK, 10, 15)] == ["a", "€a"]


def test_a_character_no_table_in_the_chain_has_is_set_at_one_em() -> None:
    """A chain's last answer is one em: the caller substitutes before it comes to this."""
    assert width_px("£", WITH_FALLBACK, 10) == pytest.approx(10.0)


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


# --- the wide fallback: a title with an emoji, and a title in CJK --------------------

#: A real cut, with its real chain: the primary face, then the system's own wide faces.
REAL = load_cut("newsreader-400-opsz16")

#: One emoji, one CJK ideograph, one kana, and the characters that only join others.
BELL = "\U0001f514"
IDEOGRAPH = "\u6771"
KANA = "\u3042"
JOINER = "\u200d"
SELECTOR = "\ufe0f"


def test_the_wide_table_measures_an_emoji_at_one_em() -> None:
    """A system emoji face draws at one em, so the server measures one em (page kit §3)."""
    assert REAL.advance(BELL) == pytest.approx(REAL.upem)


def test_the_wide_table_measures_cjk_at_one_em() -> None:
    """A CJK ideograph and a kana are one em square by definition."""
    assert REAL.advance(IDEOGRAPH) == pytest.approx(REAL.upem)
    assert REAL.advance(KANA) == pytest.approx(REAL.upem)


def test_a_joiner_and_a_variation_selector_take_no_room() -> None:
    """They join two characters into one glyph, so charging them room would over-measure twice."""
    assert REAL.advance(JOINER) == 0
    assert REAL.advance(SELECTOR) == 0


def test_a_real_title_with_an_emoji_measures_and_breaks() -> None:
    """The refusal DK0375 hit: a title that carries a bell composes instead of dying."""
    assert REAL.has(BELL)
    lines = break_lines(f"The bell {BELL} rang", REAL, 15, 306)
    assert lines and all(line.width_px <= 306 for line in lines)


def test_a_title_in_cjk_measures_and_breaks() -> None:
    """A title in Japanese composes: every character has an advance."""
    lines = break_lines(f"{IDEOGRAPH}{KANA}{BELL}", REAL, 15, 60)
    assert lines


def test_a_character_outside_every_table_is_set_at_one_em() -> None:
    """Wide is the last resort; past it the arithmetic assumes one em and the breaker draws `?`."""
    assert width_px("\u0378", REAL, 15) == pytest.approx(15.0)


def test_a_range_table_measures_without_a_file(tmp_path: Path) -> None:
    """A table that states ranges rather than a font: the convention is the measurement."""
    (tmp_path / "ranged.json").write_text(
        json.dumps(
            {
                "cut": "ranged",
                "upem": 2000,
                "ranges": [[19968, 19999, 2000], [65039, 65039, 0]],
                "source": "no file: the convention is the measurement",
            }
        )
    )
    cut = load_cut("ranged", tmp_path)
    assert cut.advance(IDEOGRAPH) == pytest.approx(2000.0)
    assert cut.advance(SELECTOR) == 0
    assert cut.has(SELECTOR)


def test_a_range_table_that_states_no_range_is_refused(tmp_path: Path) -> None:
    """A table that measures nothing is a table with a typo, not a table with no widths."""
    (tmp_path / "empty.json").write_text(
        json.dumps(
            {"cut": "empty", "upem": 1000, "advances": {}, "source": "x.woff2", "sha256": "0" * 64}
        )
    )
    with pytest.raises(MetricsError, match="measures no codepoint"):
        load_cut("empty", tmp_path)


def test_a_range_table_needs_no_sha256_and_a_file_table_does(tmp_path: Path) -> None:
    """A table read from a file states the file's hash; a convention has no file to hash."""
    (tmp_path / "nohash.json").write_text(
        json.dumps({"cut": "nohash", "upem": 1000, "advances": {"97": 500}, "source": "a.woff2"})
    )
    with pytest.raises(MetricsError, match="sha256"):
        load_cut("nohash", tmp_path)


def test_a_cut_with_its_own_fallback_still_ends_at_the_wide_table(tmp_path: Path) -> None:
    """The chain is the table's own fallback, then the system's wide faces: never a guess."""
    (tmp_path / "first.json").write_text(
        json.dumps(
            {
                "cut": "first",
                "upem": 1000,
                "advances": {"97": 500},
                "source": "first.woff2",
                "sha256": "1" * 64,
                "fallback": "second",
            }
        )
    )
    (tmp_path / "second.json").write_text(
        json.dumps(
            {
                "cut": "second",
                "upem": 1000,
                "advances": {"98": 250},
                "source": "second.woff2",
                "sha256": "2" * 64,
            }
        )
    )
    cut = load_cut("first", tmp_path)
    assert cut.advance("b") == pytest.approx(250.0)
    # neither table has the bell, and the wide table in the committed directory answers
    assert cut.advance(BELL) == pytest.approx(cut.upem)


# --- one refusal type, so a caller records a refusal instead of crashing -------------


def test_a_typeset_refusal_is_a_refusal_and_still_a_value_error() -> None:
    """One base type for every refusal, and the old catches keep working (no test churn)."""
    from app.curated.errors import Refusal

    with pytest.raises(Refusal):
        break_lines("aa", _every_letter("a"), 40, 10)  # a glyph wider than the whole measure
    assert issubclass(MetricsError, Refusal) and issubclass(MetricsError, ValueError)
    assert issubclass(OversetError, Refusal) and issubclass(OversetError, ValueError)


def test_catching_the_refusal_type_catches_a_glyph_wider_than_the_measure() -> None:
    """A caller that catches one type stops needing a list of the engine's errors."""
    from app.curated.errors import Refusal

    with pytest.raises(Refusal):
        break_lines("aa", _every_letter("a"), 40, 10)


def test_a_single_glyph_wider_than_the_whole_measure_is_refused() -> None:
    """One character cannot be cut, so a measure narrower than one glyph has no line at all."""
    with pytest.raises(OversetError, match="wider than"):
        break_lines("aa", _every_letter("a"), 40, 10)  # 20 px a letter in a 10 px measure
