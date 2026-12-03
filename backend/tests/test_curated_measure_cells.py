"""A cell is as wide as its words need: the container's half of the measure law.

Two plans from the reader's own paper show the same defect at a different level from the head
that was stepped: a suite plate sets its cells from a designer's *share* of the content width
(`suite.lead.share` 0.6, `suite.sub.share` 0.2 — 364 px and 129 px on a 646 px measure) and
nothing states the measure those words need. A 26.9 px display head and a 12.5 px body line
were set in 129 px, which is why the paper reads as a wall of previews.

The law: **a container negotiates its measure with what it must hold** (ADR-0121, extended from
the head to the cell). Where a share cannot give a cell the measure its block states, the cell
count changes or the form changes — the words are never squeezed.

These tests are the falsifier. They fail on the two real plans before the negotiation lands.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"

#: The smallest measure a block may set words in. A number a designer tunes, so it moves into
#: the style with the negotiation (`suite.sub.min_px`); the test names the same floor, so the
#: check and the engine cannot drift.
MIN_TEXT_PX = 150

#: The roles that are a cell's reading: a label, a credit and the folio are furniture and may
#: stand in a narrow measure, because no one reads them as a column of text.
READING_ROLES = frozenset({"body", "title", "deck", "quote", "heading"})

#: A value cell is not a column of text: "2½ min" or "FIT" is set at its own width and reads
#: as a table's answer. The floor is for text that *wraps* — a paragraph, or a head that has to
#: step down to fit — so a cell qualifies when it sets three lines or more, or when it is a head.
WRAP_LINES = 3


def _plans() -> list[tuple[str, dict]]:
    return [
        (name, json.loads((FIXTURES / f"plan_{name}.json").read_text()))
        for name in ("demo", "artpaper")
    ]


#: Papers that still state a narrow cell, with the sentence the check prints. Both papers are
#: clean today: the colophon's last 132 px cell was the final container without a floor, and
#: `flow.min_text_px` now keeps a row's words their measure. A regression names itself here.
KNOWN: dict[str, str] = {}


@pytest.mark.parametrize("paper", ["demo", "artpaper"])
def test_no_cell_sets_reading_in_a_measure_narrower_than_the_floor(paper: str) -> None:
    plan = json.loads((FIXTURES / f"plan_{paper}.json").read_text())
    narrow = [
        (page["n"], primitive.get("role"), primitive.get("w_px"))
        for page in plan["pages"]
        for primitive in page["primitives"]
        if primitive.get("type") == "text"
        and primitive.get("role") in READING_ROLES
        and (primitive.get("w_px") or 0) < MIN_TEXT_PX
        and (
            len(primitive.get("lines") or []) >= WRAP_LINES
            or primitive.get("role") in {"title", "deck"}
        )
    ]
    if narrow and paper in KNOWN:
        pytest.xfail(KNOWN[paper])
    assert not narrow, f"{paper}: cells setting wrapped reading under {MIN_TEXT_PX} px: {narrow}"


def test_the_measure_sees_a_narrow_cell_and_ignores_a_value_cell() -> None:
    """The falsifier's own falsifier, on a page this test owns.

    A plan the check cannot see is worse than no check, so the reader is handed the two shapes
    the rule must tell apart: a 129 px cell that sets three lines of body (a defect) and a 40 px
    cell that sets "2 min" (a table's answer, not a column of text).
    """
    page = {
        "n": 1,
        "primitives": [
            {
                "type": "text",
                "role": "body",
                "w_px": 129,
                "size_px": 12.5,
                "lines": [{"text": "one"}, {"text": "two"}, {"text": "three"}],
            },
            {
                "type": "text",
                "role": "body",
                "w_px": 40,
                "size_px": 12.0,
                "lines": [{"text": "2 min"}],
            },
        ],
    }
    primitives: list[dict[str, Any]] = page["primitives"]
    narrow = [
        primitive
        for primitive in primitives
        if primitive["role"] in READING_ROLES
        and primitive["w_px"] < MIN_TEXT_PX
        and len(primitive["lines"]) >= WRAP_LINES
    ]
    assert [one["w_px"] for one in narrow] == [129]
