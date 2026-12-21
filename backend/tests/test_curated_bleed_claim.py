"""A part's bleed is a claim on trim edges, and one function turns it into a box (GAP-22)."""

from __future__ import annotations

from app.curated.flow.page_primitives import claim_bleed

TRIM = (794, 1123)
BOX = (74, 200, 646, 300)


def test_no_claim_or_no_trim_is_the_box_as_measured() -> None:
    assert claim_bleed(BOX, (), TRIM) == BOX
    assert claim_bleed(BOX, ("left", "right"), None) == BOX


def test_each_edge_moves_only_its_own_side() -> None:
    assert claim_bleed(BOX, ("left",), TRIM) == (0, 200, 720, 300)
    assert claim_bleed(BOX, ("right",), TRIM) == (74, 200, 720, 300)
    assert claim_bleed(BOX, ("head",), TRIM) == (74, 0, 646, 500)
    assert claim_bleed(BOX, ("foot",), TRIM) == (74, 200, 646, 923)


def test_a_part_claiming_both_sides_spans_the_page_whatever_it_measured() -> None:
    """Second consumer: a foot-bleed claims foot+sides; a narrow box and a wide one both span."""
    for box in (BOX, (74, 200, 300, 300), (0, 200, 794, 300)):
        assert claim_bleed(box, ("left", "right"), TRIM)[0::2] == (0, 794)
    assert claim_bleed(BOX, ("left", "right", "foot"), TRIM) == (0, 200, 794, 923)


def test_the_phone_trim_is_its_own() -> None:
    assert claim_bleed((22, 100, 346, 200), ("left", "right"), (390, 844)) == (0, 100, 390, 200)
