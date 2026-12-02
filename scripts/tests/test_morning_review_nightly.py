"""What the 05:30 job says about itself on the morning page.

The page must never look cleaner than the run that made it: a measure that failed, a database that
was waited for, a single compose — each is one clause the reader can act on. These tests hold the
wording to what the status states, and hold it silent when the status states nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "morning_review"))

import nightly  # noqa: E402  # pyrefly: ignore[missing-import]


def test_a_measured_morning_says_what_it_spent_and_that_it_composed_twice() -> None:
    line = nightly.line(
        {
            "database": {"attempts": 1, "waited_seconds": 0.2, "answered": True},
            "measure": {"ok": True, "pictures": 10, "requests": 24, "seconds": 2.8},
            "compose": {"passes": 2},
        }
    )
    assert "measured 10 printed picture(s)" in line
    assert "24 request(s) (2.8 s)" in line
    assert "2 compose(s)" in line
    assert "database" not in line


def test_a_morning_that_could_not_measure_says_so_and_names_the_pass() -> None:
    line = nightly.line(
        {"measure": {"ok": False, "error": "dns lookup failed"}, "compose": {"passes": 1}}
    )
    assert "could not measure the printed pictures (dns lookup failed)" in line
    assert "first pass" in line
    assert "`unmeasured`" in line


def test_a_measured_morning_with_no_reason_states_that_the_reason_is_unstated() -> None:
    """A refusal with no stated cause is stated as unsteted, never dressed as a success."""
    line = nightly.line({"measure": {"ok": False}})
    assert "(no reason stated)" in line


def test_a_database_that_answered_late_is_reported_once() -> None:
    line = nightly.line({"database": {"attempts": 3, "waited_seconds": 15.4, "answered": True}})
    assert "answered after 3 attempts (15.4 s)" in line


def test_a_database_that_never_answered_says_which_days_the_paper_is_made_of() -> None:
    line = nightly.line({"database": {"attempts": 9, "waited_seconds": 1200.0, "answered": False}})
    assert "did not answer" in line
    assert "days already exported" in line


def test_no_status_means_no_line_rather_than_a_clean_one() -> None:
    """An older page keeps its own silence instead of borrowing a success from nowhere."""
    assert nightly.line(None) == ""
    assert nightly.line({}) == ""


def test_a_stale_measured_corpus_is_reported_with_both_shapes() -> None:
    """A day measured under an earlier shape prints unmeasured; the page must say why (NR1c)."""
    line = nightly.line(
        {
            "measure": {
                "ok": True,
                "pictures": 10,
                "requests": 24,
                "seconds": 2.8,
                "stale": {
                    "kind": "measured",
                    "code": "measured.stale",
                    "params": {
                        "day": "day-2026-12-01",
                        "overlay_digest": "65f4da8da54c",
                        "code_digest": "9ed1b0c1027d",
                    },
                },
            }
        }
    )
    assert "measured corpus is stale" in line
    assert "day-2026-12-01 was measured under 65f4da8da54c" in line
    assert "this build measures under 9ed1b0c1027d" in line
    assert "`unmeasured`" in line


def test_a_fresh_overlay_is_not_reported_as_stale() -> None:
    """The positive control: a page that read its own shape says nothing about drift."""
    line = nightly.line({"measure": {"ok": True, "pictures": 3, "requests": 4, "seconds": 1.0}})
    assert "stale" not in line


def test_a_morning_that_could_not_show_every_picture_names_the_count() -> None:
    """NX1: 1 Dec's page carried 24 empty picture draws and said nothing. Never again."""
    line = nightly.line(
        {
            "measure": {"ok": True, "pictures": 10, "requests": 24, "seconds": 2.8},
            "compose": {"passes": 2},
            "pictures": {
                "draws": 96,
                "missing": 24,
                "items": ["i1", "i2"],
                "named": ["The real reason (News)", "Enough with all these fashion weeks (News)"],
                "more": 10,
                "pages": {"a4:14": ["i1"]},
            },
        }
    )
    assert "24 of 96 printed picture(s) could not be fetched" in line
    assert "The real reason (News), Enough with all these fashion weeks (News) and 10 more" in line
    assert "i1" not in line, "a uuid is not a story"
    assert "do not judge its art" in line


def test_a_morning_that_showed_every_picture_says_nothing_about_pictures() -> None:
    line = nightly.line({"compose": {"passes": 1}, "pictures": {"draws": 96, "missing": 0}})
    assert "picture" not in line, line
