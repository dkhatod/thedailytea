"""The line breaker's bounded memo (PERF, slot 2, F3).

One day asks for the same text at the same measure thousands of times. The memo must
reuse the measured lines without losing the structured reasons each caller records.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.curated.contracts.common import Reason
from app.curated.typeset import Cut, break_lines
from app.curated.typeset import lines as line_rules

STUB = Cut(
    cut="stub-400",
    upem=1000,
    advances={ord("a"): 500, ord(" "): 500},
    source="stub.woff2",
    sha256="0" * 64,
)
WORD = "aaaaaaaaaaaaaaaaaaaa"
TEXT = f"{WORD} \u21a9"


def _pieces_spy(monkeypatch: Any) -> list[str]:
    original = line_rules._pieces
    seen: list[str] = []

    def spy(text: str) -> Any:
        seen.append(text)
        return original(text)

    monkeypatch.setattr(line_rules, "_pieces", spy)
    return seen


def test_a_repeated_measure_replays_the_lines_and_the_reasons(monkeypatch: Any) -> None:
    """A hit reproduces both the break and every finding, into the caller's own list."""
    seen = _pieces_spy(monkeypatch)
    first_findings: list[Reason] = []
    second_findings: list[Reason] = []
    cut = replace(STUB)
    first = break_lines(TEXT, cut, 10, 30, findings=first_findings)
    second = break_lines(TEXT, cut, 10, 30, findings=second_findings)

    assert len(seen) == 1, f"the same measure was broken twice: {len(seen)} breaks"
    assert second == first
    assert second_findings == first_findings
    assert second_findings is not first_findings
    assert {reason.code for reason in first_findings} == {
        "typeset.glyph_missing",
        "fit.word_wider_than_measure",
    }


def test_every_changed_line_input_misses_the_memo(monkeypatch: Any) -> None:
    """Text, cut, size, measure and tracking are the whole key; findings are not in it."""
    seen = _pieces_spy(monkeypatch)
    cut = replace(STUB)
    other = replace(STUB, sha256="1" * 64)
    break_lines(TEXT, cut, 10, 30, findings=[])
    break_lines(TEXT, cut, 10, 30, findings=[])
    break_lines(TEXT, other, 10, 30)
    break_lines(f"{TEXT}a", cut, 10, 30)
    break_lines(TEXT, cut, 11, 30)
    break_lines(TEXT, cut, 10, 31)
    break_lines(TEXT, cut, 10, 30, tracking_px=1)

    assert len(seen) == 6, f"a changed input hit the memo: {len(seen)} breaks for 6 keys"


@pytest.mark.parametrize("tracking", [0.0, 1.0])
def test_a_memo_hit_keeps_tracked_widths(tracking: float) -> None:
    """Tracking is part of the drawn width, so a cached line must not drop it."""
    cut = replace(STUB)
    plain = break_lines("a a", cut, 10, 30, tracking_px=tracking)
    assert [line.width_px for line in plain] == pytest.approx([15.0 + 3 * tracking])
    cached = break_lines("a a", cut, 10, 30, tracking_px=tracking)
    assert [line.width_px for line in cached] == pytest.approx([15.0 + 3 * tracking])
