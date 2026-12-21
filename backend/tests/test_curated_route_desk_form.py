"""A real desk with a form does not lose it: the captured news desk keeps its route."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from tests.curated_editor_fixtures import styled_direction

STYLE = load_style()
CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "measured"


def test_a_real_desk_keeps_its_form() -> None:
    """The captured news desk still selects its route and draws its form from style data."""
    if not (CORPUS / "day-2026-11-28.json").is_file():
        pytest.skip("the corpus day is not in this checkout")
    day = one_day_edition("day-2026-11-28", directory=CORPUS, desks=True)
    route = day.plan.art.route
    assert route is not None and route.desk_id == "news"
    art = styled_direction(day.plan, {item.item_id: item for item in day.pool}, STYLE)
    assert art.forms, "the routed desk lost its form"
    assert art.forms[0].route_id == route.route_id
