"""Characterize quiet-note paths before designing opening recovery.

These tests describe current behavior, not the desired page contract.
"""

import pytest

from app.composition.layout import Block, PageGeometry, Section, place
from app.composition.page_snapshot import PageContractError
from app.composition.plan import solve
from app.composition.typography import TypeSpec
from tests.test_layout_pages import _story


def test_fixed_and_automatic_layout_treat_empty_section_differently() -> None:
    sections = [
        Section("front", (Block("front", (_story(1),), style="lead"),)),
        Section("quiet", (Block("empty", ()),)),
        Section("later", (Block("later", (_story(1),), style="story"),)),
    ]
    geometry, spec = PageGeometry(), TypeSpec()
    automatic = solve(sections=sections, geometry=geometry, type_spec=spec)
    fixed = place(
        sections=sections,
        geometry=geometry,
        type_spec=spec,
        spans=[[12]] * len(sections),
        masthead=True,
    )
    assert automatic.notes == ()
    assert [(note.section_key, note.page) for note in fixed.notes] == [("quiet", "B1")]


def test_automatic_layout_gives_an_all_cut_first_section_s_page_to_the_next() -> None:
    """A section that printed nothing does not leave a page that opens nothing.

    Before the progress guard this left an empty A1 and printed `second` on B1.
    """
    sections = [
        Section("first", (Block("first", (_story(10_000),)),)),
        Section("second", (Block("second", (_story(1),)),)),
    ]
    plan = solve(sections=sections, geometry=PageGeometry(), type_spec=TypeSpec())
    assert [(p.section_key, p.page) for p in plan.placements] == [("second", "A1")]
    assert plan.page_count == 1
    assert plan.cuts[0].params["reason"] == "front_page"


def test_fixed_layout_rejects_a_quiet_note_only_page() -> None:
    sections = [
        Section("front", (Block("front", (_story(1),), style="lead"),)),
        Section("quiet", (Block("empty", ()),)),
        Section("middle", (Block("middle", (_story(330),), style="story"),)),
        Section("last", (Block("last", (_story(1),), style="story"),)),
    ]
    with pytest.raises(PageContractError, match="page_count"):
        place(
            sections=sections,
            geometry=PageGeometry(),
            type_spec=TypeSpec(),
            spans=[[12]] * len(sections),
            masthead=True,
        )
