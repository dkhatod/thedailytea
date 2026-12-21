"""The FormRoute seam: style order seeds a paper; the critic chooses the winner."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIRECTION = ROOT / "backend/app/curated/editor/direction.py"
PLAN = ROOT / "backend/app/curated/editor/edition_plan.py"
WORDS = ROOT / "backend/app/curated/styles/magazine/words.json"


def test_direction_stamps_a_route_and_never_picks_one() -> None:
    source = DIRECTION.read_text()
    assert "select_routes" not in source
    assert "decisions[0]" not in source
    assert "route_override" in source


def test_the_plan_maker_seeds_the_incumbent_from_style_order() -> None:
    source = PLAN.read_text()
    assert "route_override = seed_decision(" in source
    assert "route_override=route_override" in source


def test_every_route_reason_code_has_a_style_sentence() -> None:
    sentences = json.loads(WORDS.read_text())["reason_text"]
    for code in ("route.candidate", "route.preference", "route.closing"):
        assert code in sentences
        assert sentences[code]["says"]
