"""The morning review's reading of the judge: one line per page, one summary per edition.

The judge states its findings in the bundle the composer wrote (`ORDER.md` C2); this module
reads them for the page the owner opens. The falsifiers: a finding lands on its own page and
nowhere else, its loudness is the judge's, the paper's sentence wins over the code when words
exist, and an edition with no art findings says so rather than claiming a pass (checklist 67).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "morning_review"))

import findings  # noqa: E402  # pyrefly: ignore[missing-import] - beside its builder

WORDS = {
    "reason_text": {
        "ghost.absent": {
            "says": "{count} page(s) print no running head.",
            "control": "every page states its running head",
        },
        "ma.unplanned": {"says": "One empty region takes {share} of the page.", "control": "air"},
    }
}


def _bundle(*rows: dict[str, Any]) -> dict[str, Any]:
    """One A4 frame stating the findings a test puts on it."""
    return {
        "frames": [
            {"frame": {"frame_id": "phone"}, "findings": []},
            {"frame": {"frame_id": "a4"}, "findings": list(rows)},
        ]
    }


def _art(code: str, page: int, severity: str = "error", **params: object) -> dict[str, Any]:
    """One art finding as the judge writes it: the page and the loudness ride its params."""
    return {
        "kind": "art",
        "page_n": 0,
        "code": code,
        "params": {"page": page, "severity": severity, **params},
    }


def test_a_finding_lands_on_its_own_page_and_keeps_its_loudness() -> None:
    """The page number the judge states routes the line; nothing else does."""
    rows = findings.of(_bundle(_art("ma.unplanned", 7, share=0.288)), WORDS)
    assert [row.page for row in rows] == [7]
    assert rows[0].severity == "error"
    assert rows[0].rule == "ma"
    assert findings.page_lines(rows, 7) == (
        "ma.unplanned · error — One empty region takes 0.288 of the page.",
    )
    assert findings.page_lines(rows, 8) == ()


def test_page_zero_is_an_edition_finding_and_prints_in_the_summary_only() -> None:
    """A finding about the edition belongs to no page; it must still reach the reader."""
    rows = findings.of(_bundle(_art("lineage.unmeasured", 0)), WORDS)
    assert [row.page for row in rows] == [0]
    assert "About the edition" in findings.summary(rows)


def test_the_error_prints_before_the_warning_on_one_page() -> None:
    """A page's one error is never buried under its warnings."""
    rows = findings.of(
        _bundle(_art("dominant.split", 12, "warn"), _art("ghost.absent", 12, "error", count=2)),
        WORDS,
    )
    assert [row.severity for row in rows] == ["error", "warn"]
    assert "2 page(s) print no running head." in findings.page_lines(rows, 12)[0]


def test_the_papers_words_win_and_a_code_without_words_still_states_its_numbers() -> None:
    """An unwritten sentence must not hide a rule: the code and its numbers print instead."""
    stated = findings.of(_bundle(_art("hidden.subject", 5, coverage=0.42)), WORDS)
    line = findings.page_lines(stated, 5)[0]
    assert line.startswith("hidden.subject · error — ")
    assert "coverage 0.42" in line


def test_a_finding_that_is_not_the_art_laws_is_ignored() -> None:
    """The rhythm critic's and the editor's reasons are not this reading's business."""
    bundle = _bundle({"kind": "critic", "page_n": 3, "code": "type.below_floor", "params": {}})
    assert findings.of(bundle, WORDS) == ()


def test_an_edition_with_no_art_finding_says_so_and_that_is_not_a_pass() -> None:
    """Checklist 67: zero findings must be stated as zero, never dressed as an approval."""
    assert findings.of(_bundle(), WORDS) == ()
    assert findings.summary(()) == "The judge: no finding on this edition."


def test_the_summary_counts_by_rule_for_the_edition() -> None:
    """One line per edition: how many, on how many pages, and which rules made them."""
    rows = findings.of(
        _bundle(
            _art("ghost.absent", 2, count=1),
            _art("ghost.absent", 4, count=2),
            _art("ma.unplanned", 7, share=0.288),
        ),
        WORDS,
    )
    line = findings.summary(rows)
    assert line.startswith("The judge: 3 finding(s) on 3 page(s) — ghost 2 · ma 1")
    assert "(3 error)" in line
