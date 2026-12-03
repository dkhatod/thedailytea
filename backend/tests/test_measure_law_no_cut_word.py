"""A head's size follows its measure, and a word is never cut (the measure law).

The engine chose a head's size from the style and a measure from the block, and nothing compared
them. A reader's paper printed 44 px display heads in a 141 px column, so the breaker did what its
own docstring says and cut the pieces that could not fit: "Verstapp/en", "Cal/ifornia". The words
below are that page's own.
"""

from __future__ import annotations

import pytest

from app.curated.flow.book import cuts_for
from app.curated.styles import load_style
from app.curated.typeset import Cut
from app.curated.typeset.lines import fits_unbroken, widest_piece_px


@pytest.fixture(scope="module")
def cut() -> Cut:
    """The head face the style sets these very words with."""
    return cuts_for(load_style())["fraunces-600-opsz44"]


@pytest.mark.parametrize("word", ["Verstappen", "California", "condemns"])
def test_a_44px_head_does_not_fit_a_141px_column(cut: Cut, word: str) -> None:
    """The page's own numbers: no piece of these words fits, so every line was a cut word."""
    assert not fits_unbroken(word, cut, 44.0, 141.0)
    assert widest_piece_px(word, cut, 44.0) > 141.0


@pytest.mark.parametrize("word", ["Verstappen", "California", "condemns"])
def test_the_same_word_fits_once_the_size_follows_the_measure(cut: Cut, word: str) -> None:
    """There is always a smaller size that holds the word whole; the law finds it often."""
    assert fits_unbroken(word, cut, 16.0, 141.0), "16 px is the brief's own size (row-title)"


def test_a_running_head_fits_its_measure_at_its_own_size(cut: Cut) -> None:
    """The law is not a floor on size: a head that already fits is left alone."""
    assert fits_unbroken("Trump condemns decision", cut, 24.0, 306.0)


def test_the_widest_piece_is_a_word_and_not_a_whole_line(cut: Cut) -> None:
    """Measured piece by piece: the number that matters is the longest word, not the line."""
    from app.curated.typeset import width_px

    line = "the U S faces likely population loss for first time in history"
    assert widest_piece_px(line, cut, 17.0) == widest_piece_px("population", cut, 17.0)
    assert widest_piece_px(line, cut, 17.0) < width_px(line, cut, 17.0)


def test_fit_lines_holds_the_readers_word_whole(cut: Cut) -> None:
    """The pour's door: ask for a head in a 141 px cell, get a size and lines that agree."""
    from app.curated.typeset import fit_lines

    reasons: list = []
    size, lines = fit_lines("Verstappen wins", cut, 44.0, 141.0, findings=reasons)
    assert size < 44.0, "the size followed the measure"
    assert max(line.width_px for line in lines) <= 141.0
    assert "".join(line.text for line in lines).replace(" ", "") == "Verstappenwins"
    assert reasons[0].code == "fit.head_stepped", "the step is stated first"
    assert "Verstappen" in " ".join(line.text for line in lines), "the word is whole"
    step = reasons[0].params
    assert step["measure_px"] == 141.0 and step["word_px"] > 141.0
    assert step["to_px"] == size


def test_fit_lines_leaves_a_head_that_already_fits(cut: Cut) -> None:
    """No reason, no movement: the law is silent when the measure can hold the words."""
    from app.curated.typeset import fit_lines

    reasons: list = []
    size, lines = fit_lines("Trump condemns decision", cut, 24.0, 306.0, findings=reasons)
    assert size == 24.0 and not reasons
    assert max(line.width_px for line in lines) <= 306.0


def test_fit_lines_states_a_word_the_floor_cannot_hold(cut: Cut) -> None:
    """An impossible cell is refused with numbers: the floor is stated, not silently cut."""
    from app.curated.typeset import fit_lines

    reasons: list = []
    size, _lines = fit_lines("Verstappen", cut, 44.0, 40.0, findings=reasons)
    assert size == round(44.0 * 0.45, 1), "stopped at the floor"
    codes = [r.code for r in reasons]
    assert codes[0] == "fit.head_stepped"
    assert "fit.word_too_wide" in codes
    refusal = next(r for r in reasons if r.code == "fit.word_too_wide")
    assert refusal.params["measure_px"] == 40.0
