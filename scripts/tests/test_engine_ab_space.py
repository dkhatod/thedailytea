"""Falsifiers for the A/B row's space numbers and the ruling's rendering from data.

`slack_px` alone once argued against the page the owner preferred: on set 11's page 11 the
rejected pane had *smaller* foot slack (1 px against 12) and a bigger mid-column hole (36 against
19). The first test below is a synthetic version of exactly that shape, so a change that goes back
to measuring the foot alone fails here rather than in front of the owner.

The last test renders the artefact from `costs.json` and `changes.json` alone — no composition —
because the ruling has to stay a row of data: 3.1x must never appear without the page count it
kept, and the three space numbers must stand beside it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "probes"))
sys.path.insert(0, str(SCRIPTS / "edition_reel"))
sys.path.insert(0, str(SCRIPTS.parent / "backend"))

import engine_ab  # noqa: E402  # pyrefly: ignore[missing-import]
from engine_ab_space import FRAMES, measure, spaces  # noqa: E402  # pyrefly: ignore[missing-import]

from app.curated.contracts.page_plan import Page, Primitive  # noqa: E402

FRAME = FRAMES["a4"]


def _rule(y: int, height: int = 100) -> Primitive:
    """A drawn box at a height: any primitive's box is ink, and a rule needs no lines."""
    return Primitive(type="rule", x_px=40, y_px=y, w_px=300, h_px=height, role="rule")


def _page(*boxes: int) -> Page:
    return Page(n=1, role="body", slack_px=0, primitives=[_rule(y) for y in boxes])


def test_slack_alone_recommends_the_page_the_owner_rejected() -> None:
    """The rejected pane had smaller foot slack and a bigger hole: foot alone prefers it."""
    full = _page(100, 140, 500)  # last box ends at 600: a large foot, no big interior gap
    holed = _page(100, 400, 900)  # last box ends at 1000: a small foot, a 300 px hole
    assert measure(FRAME, holed).foot_px < measure(FRAME, full).foot_px
    assert measure(FRAME, holed).hole_px > measure(FRAME, full).hole_px
    assert measure(FRAME, holed).air_px > measure(FRAME, full).air_px


def test_the_largest_hole_names_the_two_primitives_it_stands_between() -> None:
    """A hole is a number a reader can check: it names what the eye sees above and below it."""
    space = measure(FRAME, _page(100, 400, 900))
    assert space.hole_px == 400
    assert space.between == ("rule/rule@400 ''", "rule/rule@900 ''")


def test_interior_air_counts_the_foot_once_and_never_as_air() -> None:
    """The gap under a column's last box is the page's foot; counting it as air double-counts."""
    two = measure(FRAME, _page(100, 400))  # 200 px between, then the foot
    assert two.air_px == 200
    assert two.foot_px > 0


def test_a_plan_without_a_frame_measures_nothing_instead_of_zero() -> None:
    """A synthetic plan has no frame: `{}` says "not measured", a zero would read as "no air"."""
    assert spaces({"pages": [{"n": 1, "primitives": []}]}) == {}


def _records() -> tuple[dict, dict]:
    """The two data files the artefact is made from, in the shape the run writes them."""
    engines = [
        {
            "label": "A · desks · ladder",
            "slug": "desks-ladder",
            "day": "live-2026-11-16",
            "desks": True,
            "pin": None,
            "step": -0.5,
            "pages": 30,
            "composes": 0,
            "seconds": 0.07,
            "peak_mb": 173.7,
            "cache_hit": True,
            "fresh": False,
            "variant": "",
        },
        {
            "label": "A · shot twice",
            "slug": "desks-ladder-fresh",
            "day": "live-2026-11-16",
            "desks": True,
            "pin": None,
            "step": -0.5,
            "pages": 30,
            "composes": 196,
            "seconds": 62.45,
            "peak_mb": 1016.6,
            "cache_hit": False,
            "fresh": True,
            "variant": "",
        },
        {
            "label": "B · desks · pin -0.5",
            "slug": "desks-pin-0.5",
            "day": "live-2026-11-16",
            "desks": True,
            "pin": -0.5,
            "step": -0.5,
            "pages": 30,
            "composes": 64,
            "seconds": 26.65,
            "peak_mb": 1018.6,
            "cache_hit": False,
            "fresh": False,
            "variant": "",
        },
    ]
    rooms = ({"foot_px": 12, "air_px": 34, "hole_px": 0, "between": []},)
    changes = {
        "schema": "tdt.engine-ab.changes.v2",
        "frame": "a4",
        "claim": {"code": 0, "line": "the 1 control(s) drew 30 pages byte-identically"},
        "notes": [],
        "pairs": [
            {
                "title": "desks honoured · pinned to the step the ladder chose",
                "a": "desks-ladder",
                "b": "desks-pin-0.5",
                "pages_differ": 0,
                "counts": {"identical": 2},
                "rows": [
                    {
                        "n": 1,
                        "kind": "identical",
                        "text": "one page, two engines, the same boxes",
                        "a_space": rooms[0],
                        "b_space": {
                            "foot_px": 1,
                            "air_px": 50,
                            "hole_px": 83,
                            "between": ["a", "b"],
                        },
                    },
                    {
                        "n": 2,
                        "kind": "identical",
                        "text": "the second page",
                        "a_space": rooms[0],
                        "b_space": None,
                    },
                ],
            }
        ],
        "pixel_changed": [],
        "controls": [
            {
                "day_class": "desks honoured",
                "identical": True,
                "differing": [],
                "compared": 30,
            }
        ],
    }
    return {"schema": "tdt.engine-ab.costs.v1", "pictures": {}, "engines": engines}, changes


def test_the_ruling_row_renders_from_the_two_records_alone(tmp_path: Path) -> None:
    """No composition: the row that says 3.1x carries the pages it kept and the room spent."""
    costs, changes = _records()
    (tmp_path / "costs.json").write_text(json.dumps(costs))
    (tmp_path / "changes.json").write_text(json.dumps(changes))
    assert engine_ab.render_saved(tmp_path) == 0
    page = (tmp_path / "index.html").read_text()
    assert "3.1x" in page, "the saving is divided by the fresh shot, not by the cache hit"
    assert "0 of 2</td>" in page, "the saving states the pages it kept in its own cell"
    assert "12 · 34 · 0" in page, "foot · air · largest hole, for the ladder"
    assert "1 · 50 · 83" in page, "the rejected pane's smaller foot and bigger hole are shown"
    assert "shown at 38% of the a4 frame" in page, "a thumbnail states its scale"
    assert "foot · air · hole px" in page, "the page row carries the three numbers"


def test_a_re_render_prints_the_pair_row_a_lane_quotes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A lane that quotes a pair's three numbers must read them, not re-derive them.

    The first set-11 report mixed a real foot reading with air and hole numbers no plan in the
    evidence carried, and the landing report quoted the identity pair's 1800 · 10324 · 492 for a
    pair whose panes differ. Both were avoidable by one printed row: foot · air · hole for A and
    B, beside `pages differ`, straight out of `changes.json`.
    """
    costs, changes = _records()
    (tmp_path / "costs.json").write_text(json.dumps(costs))
    (tmp_path / "changes.json").write_text(json.dumps(changes))
    assert engine_ab.render_saved(tmp_path) == 0
    printed = capsys.readouterr().out
    assert "space   A 24 · 68 · 0" in printed, "foot and air add over the two pages, A named"
    assert "B 1 · 50 · 83" in printed, "the B pane's row is printed beside it"
