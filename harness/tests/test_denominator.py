"""One home for the string that says how much of a population an instrument measured.

Seven instruments in this tree printed a rate over a subset without printing the subset (ADR 0195).
The fix is not seven formats: it is one function and four answers. Below the floor it says
``UNKNOWN``, an empty eligible set is ``nothing eligible`` and never ``0 %``, and an instrument that
counts more items than exist is a ``CONTRADICTION`` rather than a fine-looking ratio.

| rule | the accident it prevents |
| ---- | ------------------------ |
| above/at the floor | a reader trusting a rate whose population was never named |
| below the floor | ``2/7`` printed as if it spoke for 273 files |
| no floor declared | ``329/414`` read as a failure when the fraction *is* the measurement |
| eligible == 0 | an empty store printed as ``0 %`` -- "not tried" read as "measured zero" |
| measured > eligible | an over-counting instrument looking healthy |
| never a bare percentage | a page inventing its own confidence beside this one |

The floor is **opt-in** (review of `lane/denominator`, finding 4): one number compared seven
populations of three different kinds, and two of those kinds can never reach it. ``floor=None``
prints the rate and the word ``PARTIAL``; a caller whose population can actually change declares
``floor=FLOOR`` and gets a certificate.
"""

from __future__ import annotations

import re

import pytest

from harness.core.denominator import FLOOR, denominator  # pyrefly: ignore[missing-import]


def test_without_a_floor_the_rate_is_printed_and_called_partial() -> None:
    """No floor declared: the fraction is the whole measurement, and it is not a failure."""
    assert denominator(329, 414) == "329/414 (79.5 %) — PARTIAL"


def test_a_declared_floor_still_certifies_and_still_refuses() -> None:
    """79.5 % does not read as a failure; 80.0 % does not read as a certificate unless asked."""
    assert denominator(332, 415, floor=FLOOR) == "332/415 (80.0 %)"
    assert denominator(329, 414, floor=FLOOR) == "329/414 — UNKNOWN (below 0.80)"
    assert denominator(329, 414) != denominator(329, 414, floor=FLOOR)


def test_a_floor_is_never_the_default_because_nothing_asks_for_a_certificate() -> None:
    """The default answer carries no verdict above UNKNOWN: it prints the denominator and PARTIAL."""
    assert denominator(1, 1) == "1/1 (100.0 %) — PARTIAL"
    assert "PARTIAL" in denominator(0, 5)


def test_above_the_floor_it_prints_the_fraction_and_the_rate() -> None:
    assert denominator(12, 15, floor=FLOOR) == "12/15 (80.0 %)"


def test_below_the_floor_it_says_unknown_and_names_the_floor() -> None:
    assert denominator(1, 5, floor=FLOOR) == "1/5 — UNKNOWN (below 0.80)"


def test_an_empty_eligible_set_is_unknown_and_never_a_percentage() -> None:
    assert denominator(0, 0) == "0/0 — UNKNOWN (nothing eligible)"


def test_more_measured_than_eligible_is_a_contradiction() -> None:
    assert denominator(16, 15) == "16/15 — CONTRADICTION"


def test_exactly_at_the_floor_prints_the_rate_and_one_item_below_does_not() -> None:
    """15/15 is a measured whole; 11/14 is 78.6 %, and a floor is a floor."""
    assert denominator(15, 15, floor=FLOOR) == "15/15 (100.0 %)"
    assert denominator(11, 14, floor=FLOOR) == "11/14 — UNKNOWN (below 0.80)"


def test_exactly_the_floor_ratio_prints_n_and_not_unknown() -> None:
    """12/15 is exactly 0.80: the floor is inclusive, or "at the floor" means nothing."""
    assert denominator(12, 15, floor=FLOOR) == "12/15 (80.0 %)"


def test_the_floor_is_a_parameter_because_a_cheap_instrument_may_need_a_lower_one() -> None:
    assert denominator(1, 2, floor=0.50) == "1/2 (50.0 %)"


def test_a_partial_is_not_a_bare_percentage_either() -> None:
    """The third verdict adds a word, never a number without its population."""
    out = denominator(3, 8)
    assert out.startswith("3/8 (") and out.endswith(" — PARTIAL"), out
    assert denominator(0, 2) == "0/2 (0.0 %) — PARTIAL"


def test_it_never_returns_a_bare_percentage() -> None:
    """The whole point of one home: a rate is never printed without its denominator beside it."""
    bare = re.compile(r"^\s*\d+(?:[.,]\d+)?\s*%\s*$")
    for measured, eligible in [(0, 0), (1, 1), (12, 15), (1, 5), (16, 15), (999, 1000)]:
        out = denominator(measured, eligible)
        assert not bare.match(out), out
        assert "/" in out, out


def test_a_measurement_it_cannot_make_is_unknown_with_its_reason() -> None:
    """A population nothing can count prints `? / ?` with the reason (ADR 0195 obligation 1)."""
    assert (
        denominator(None, None, reason="no store under .cache/")
        == "? / ? — UNKNOWN (no store under .cache/)"
    )


def test_an_unknown_population_never_prints_a_fraction_it_did_not_measure() -> None:
    assert denominator(None, None).startswith("? / ? — UNKNOWN (")
    with pytest.raises(ValueError):
        denominator(None, 5)


def test_a_reason_outranks_the_floor_because_it_is_the_stronger_fact() -> None:
    """Above the floor, but the eligible set is a lower bound: the rate is not a measurement."""
    assert (
        denominator(20, 20, reason="nothing names the population to review")
        == "20/20 — UNKNOWN (nothing names the population to review)"
    )
