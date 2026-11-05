"""The live front page must match the reference's labeled right-hand rail."""

from __future__ import annotations

import dataclasses
import json
import uuid
from itertools import pairwise
from pathlib import Path

import pytest

from app.composition.layout import (
    MASTHEAD_ROWS,
    SHARED_LABEL_ROWS,
    Block,
    BlockItem,
    PageGeometry,
    Section,
    place,
    solve,
)
from app.composition.typography import TypeSpec
from tests.brief_rail_fixture import build


def _article(title: str, words: int) -> BlockItem:
    text = " ".join(["morning"] * words)
    return BlockItem(
        item_version_id=uuid.uuid4(),
        title=title,
        text=text,
        blocks=tuple(
            {"kind": "paragraph", "text": " ".join(text.split()[start : start + 100])}
            for start in range(0, words, 100)
        ),
        source="Local desk",
    )


def _front(lead_words: int = 60, count: int = 3, style: str | None = "lead") -> Section:
    # No page budget: these tests are about where the rail prints, not about how
    # many pages the section may spend (that rule has its own tests in
    # test_layout_pages.py).
    return Section(
        key="front",
        pages=None,
        blocks=(
            Block(key="lead", style=style, items=(_article("The morning report", lead_words),)),
            Block(
                key="rail",
                style="brief",
                items=tuple(_article(f"Morning brief {i}", 100) for i in range(count)),
            ),
        ),
    )


@pytest.mark.parametrize("style", ["lead", None])
@pytest.mark.parametrize("lead_words", [20, 100, 600])
def test_the_solver_keeps_the_brief_rail_beside_the_lead(
    style: str | None, lead_words: int
) -> None:
    front = _front(lead_words=lead_words, style=style)
    plan = solve(sections=[front], geometry=PageGeometry(), type_spec=TypeSpec())
    lead = next(p for p in plan.placements if p.block_key == "lead")
    rail = [p for p in plan.placements if p.block_key == "rail"]
    assert (lead.page, lead.col, lead.col_span, lead.row) == ("A1", 0, 8, MASTHEAD_ROWS)
    assert len(rail) == 3
    assert all((p.page, p.col, p.col_span) == ("A1", 8, 4) for p in rail)
    assert rail[0].row == lead.row + SHARED_LABEL_ROWS
    assert rail[0].display.get("label") == "In Brief"
    assert plan.dropped == ()


def test_another_authored_rail_does_not_remove_the_valid_lead_rail_candidate() -> None:
    front = _front()
    front = Section(
        "front", (*front.blocks, Block("more", (_article("Another brief", 20),), style="rail"))
    )
    plan = solve(sections=[front], geometry=PageGeometry(), type_spec=TypeSpec())
    lead = next(p for p in plan.placements if p.block_key == "lead")
    rail = next(p for p in plan.placements if p.block_key == "rail")
    assert (lead.col_span, rail.col, rail.col_span) == (8, 8, 4)
    assert all(p.col_span == 4 for p in plan.placements if p.block_key == "more")
    assert plan.dropped == ()


def test_a_brief_below_another_band_still_names_its_group() -> None:
    plan = place(
        sections=[_front()], geometry=PageGeometry(), type_spec=TypeSpec(), spans=[[12, 4]]
    )
    lead, first, *_ = plan.placements
    assert first.display.get("label") == "In Brief"
    assert first.row == lead.row + lead.row_span + SHARED_LABEL_ROWS


def test_a_brief_rail_over_budget_is_cut_for_space() -> None:
    """A one-page front keeps the lead and as many briefs as the page holds."""
    front = dataclasses.replace(_front(count=9), pages=1)
    plan = place(
        sections=[front], geometry=PageGeometry(), type_spec=TypeSpec(), spans=[[8, 4]]
    )

    rail = [p for p in plan.placements if p.block_key == "rail"]
    assert rail, "the rail prints what the page holds"
    assert len(rail) < 9, "the rest of the rail needs a page the section does not have"
    assert len({p.page for p in plan.placements}) == 1
    shed = [cut for cut in plan.cuts if cut.params.get("reason") == "budget"]
    assert len(shed) == 9 - len(rail)
    assert all(cut.params.get("block") == "rail" for cut in shed)
    assert len(plan.dropped) == len(shed)


def test_a_four_line_brief_reserves_compact_pixels_not_four_body_rows() -> None:
    plan = place(sections=[_front()], geometry=PageGeometry(), type_spec=TypeSpec(), spans=[[8, 4]])
    rail = [p for p in plan.placements if p.block_key == "rail"]
    for entry in rail:
        brief = entry.display["brief"]
        assert isinstance(brief, dict)
        assert brief["headline_lines"] == 1
        assert brief["body_lines"] == 4
        # 16px headline + (4 + 4*19)px body, a reserved (4 + 15)px
        # pointer and 8px clearance = 123px; round once, then add the
        # single source row: ceil(123 / 26) + 1 = 6, not the old 208px box.
        assert entry.row_span == 6
        assert brief.get("compact") is True
    assert all(b.row == a.row + a.row_span for a, b in pairwise(rail))


def test_a_brief_is_atomic_even_at_the_bottom_of_a_page() -> None:
    front = _front(count=9)
    plan = place(sections=[front], geometry=PageGeometry(), type_spec=TypeSpec(), spans=[[8, 4]])
    rail = [p for p in plan.placements if p.block_key == "rail"]
    assert len(rail) == 9
    assert len({p.item_version_id for p in rail}) == 9
    assert all(p.part == p.parts == 1 and p.col_span == 4 for p in rail)
    assert {p.page for p in rail} == {"A1", "A2"}
    # A group that spills names itself on the next sheet as well.
    first_on_a2 = next(p for p in rail if p.page == "A2")
    assert first_on_a2.display.get("label") == "In Brief"


def test_the_browser_fixture_uses_the_current_solver_not_hand_authored_placements() -> None:
    path = (
        Path(__file__).resolve().parents[2]
        / "frontend/src/lib/server/fixtures/compact-brief-edition.json"
    )
    assert json.loads(path.read_text()) == build()
