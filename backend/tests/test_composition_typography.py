"""Text measurement (docs/composer-design.md §11).

The composer's fit rules are only worth anything if the line count is the
same on every host. These tests pin the two properties that makes that true:
the numbers come from committed metric tables, and all arithmetic is integer.

The one thing they cannot prove is that Chromium agrees. That is what the soft
page bottom absorbs (§10); see `test_every_line_fits_the_column` for the
invariant the browser is expected to respect.
"""

from __future__ import annotations

import pytest

from app.composition.typography import (
    FACE_FILES,
    FALLBACK_MILLI_EM,
    TypeSpec,
    UnknownFaceError,
    _widths,
    measure,
    wrap,
)

SPEC = TypeSpec()


def _width_px(text: str, spec: TypeSpec) -> int:
    """The string's width in whole px, read off the committed metric table.

    The test's own oracle, derived from the table rather than from the code
    under test: `wrap`'s greedy fit and this sum can then disagree, and the
    test says so. (The table lookup is the module's private `_widths` because
    the committed JSON files are its data, not a public surface.)
    """
    milli = sum(
        _widths(spec.family, spec.weight, spec.italic).get(ord(ch), FALLBACK_MILLI_EM)
        for ch in text
    )
    return -(-milli * spec.size_px // 1000)


def _uncov(text: str, spec: TypeSpec) -> set[str]:
    """Characters whose entry the committed table lacks (the fallback's stand-ins)."""
    table = _widths(spec.family, spec.weight, spec.italic)
    return {ch for ch in text if ord(ch) not in table}


NEWS = (
    "The council approved the plan on Tuesday, after four hours of argument "
    "that turned on a single question: who pays for the repairs to the "
    "riverbank, and when. The vote was seven to four."
)


def test_every_bundled_face_loads() -> None:
    for family, weight, _italic in FACE_FILES:
        spec = TypeSpec(family=family, weight=weight)
        assert measure("A short sentence.", spec).lines >= 1


def test_metrics_are_thousandths_of_an_em() -> None:
    # A space is between a fifth and a third of an em in any Latin text face.
    # A value outside that range means the table was scaled wrong.
    space = _width_px(" ", TypeSpec(size_px=1000))
    assert 200 <= space <= 340


def test_empty_text_measures_empty() -> None:
    result = measure("", SPEC)
    assert result.lines == 0
    assert result.height_px == 0
    assert result.empty


def test_one_line_height_is_the_leading() -> None:
    assert measure("Hello.", SPEC).height_px == SPEC.leading_px


def test_height_is_lines_times_leading() -> None:
    lines = measure(NEWS, SPEC).lines
    assert lines > 1
    assert measure(NEWS, SPEC).height_px == lines * SPEC.leading_px


def test_blank_line_counts_as_a_line() -> None:
    assert measure("a\n\nb", SPEC).lines == 3


def test_tabs_are_spaces() -> None:
    assert measure("a\tb", SPEC).lines == measure("a b", SPEC).lines


def test_trailing_spaces_do_not_add_a_line() -> None:
    assert wrap("a b   ", SPEC) == ("a b",)


def test_every_line_fits_the_column() -> None:
    """The invariant the browser must respect: no line overflows its column.

    If a rendered line ever exceeds the column, the composer's page-fill
    arithmetic is wrong, so this is the property to hold on to.
    """
    lines = wrap(NEWS, SPEC)
    assert len(lines) > 1
    for line in lines:
        assert _width_px(line, SPEC) <= SPEC.column_px


def test_no_text_is_lost_in_wrapping() -> None:
    lines = wrap(NEWS, SPEC)
    assert " ".join(lines) == NEWS


def test_a_word_longer_than_the_column_breaks_inside_the_word() -> None:
    word = "x" * 400
    lines = wrap(word, SPEC)
    assert len(lines) > 1
    assert "".join(lines) == word
    for line in lines:
        assert _width_px(line, SPEC) <= SPEC.column_px


def test_narrower_column_never_uses_fewer_lines() -> None:
    wide = measure(NEWS, TypeSpec(column_px=360)).lines
    narrow = measure(NEWS, TypeSpec(column_px=180)).lines
    assert narrow >= wide


def test_measurement_is_repeatable() -> None:
    first = measure(NEWS, SPEC)
    second = measure(NEWS, SPEC)
    assert first == second


def test_unknown_face_is_rejected() -> None:
    with pytest.raises(UnknownFaceError):
        TypeSpec(family="comic-sans")
    with pytest.raises(UnknownFaceError):
        TypeSpec(family="source-serif-4", weight=900)


def test_negative_or_zero_dimensions_are_rejected() -> None:
    with pytest.raises(ValueError):
        TypeSpec(size_px=0)
    with pytest.raises(ValueError):
        TypeSpec(column_px=-1)


def test_the_body_face_covers_the_latin_news_alphabet() -> None:
    sample = (
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 "
        ".,;:'\"\u2013\u2014()?!\u00a3$%&"
    )
    assert _uncov(sample, SPEC) == set()


def test_italic_and_quote_characters_are_covered() -> None:
    assert _uncov("\u201cquoted\u201d \u2018single\u2019 na\u00efve caf\u00e9", SPEC) == set()
