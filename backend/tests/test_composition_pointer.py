"""A contents pointer names a page ahead of the line that prints it.

ADR-0045 §2. The guard added in T5b dropped a pointer naming its *own* page; it
still emitted one naming an **earlier** page, so a Contents block on A2 could
tell the reader a story "continues on A1" — a page already turned
(production-t5d, third defect).

The cases are built as placements rather than composed from a layout: the guard
is the rule under test, and a layout that reached these exact page numbers would
also pin the composer's packing.
"""

from __future__ import annotations

import uuid

from app.composition.plan import _number_parts
from app.composition.sheet import Placement

STORY = uuid.UUID("11111111-1111-4111-8111-111111111111")


def _story(page: str) -> Placement:
    return Placement(
        item_version_id=STORY,
        section_key="front",
        block_key="main",
        page=page,
        row=6,
        col=0,
        col_span=12,
        row_span=10,
        display={"unit": "story"},
    )


def _contents(page: str) -> Placement:
    return Placement(
        item_version_id=STORY,
        section_key="front",
        block_key="inside",
        page=page,
        row=20,
        col=0,
        col_span=12,
        row_span=2,
        display={"look": "contents"},
    )


def _pointers(*placements: Placement) -> list[object]:
    """The page each contents line names; a line that names none is not here."""
    numbered = _number_parts(tuple(placements), set())
    return [
        placement.display.get("pointer")
        for placement in numbered
        if placement.display.get("look") == "contents" and placement.display.get("pointer")
    ]


def _lines(*placements: Placement) -> int:
    """How many contents lines the plan still draws, named or not."""
    numbered = _number_parts(tuple(placements), set())
    return sum(1 for placement in numbered if placement.display.get("look") == "contents")


def test_a_pointer_on_an_earlier_page_is_not_emitted() -> None:
    """A1 prints the story in full; the Contents block on A2 must not say "A1"."""
    assert _pointers(_story("A1"), _contents("A2")) == []
    assert _lines(_story("A1"), _contents("A2")) == 1, "the line keeps its row"


def test_a_pointer_on_its_own_page_is_not_drawn() -> None:
    """The reader is looking at the story, so the line is redundancy (T5b)."""
    assert _lines(_story("A1"), _contents("A1")) == 0


def test_a_pointer_on_a_later_page_is_emitted() -> None:
    """The case the pointer exists for, kept: the story prints after the line."""
    assert _pointers(_contents("A1"), _story("A2")) == ["A2"]


def test_a_pointer_across_a_turned_ten_is_still_later() -> None:
    """`A10` follows `A2`. Compared as text it does not, and the pointer was lost."""
    assert _pointers(_contents("A2"), _story("A10")) == ["A10"]
    # The order the placements are read in does not decide it: the page does.
    assert _pointers(_story("A10"), _contents("A2")) == ["A10"]
    assert _pointers(_contents("A10"), _story("A2")) == []
