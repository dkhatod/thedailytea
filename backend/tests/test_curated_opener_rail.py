"""The lead opener rail's layout numbers, pinned from the style data."""

from __future__ import annotations

from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.measure.block_layout import render
from tests.test_curated_opener import cuts, frame, style


def _rail(opened: bool) -> list[Part]:
    return render(
        style(),
        "lead-rail",
        BlockContext(
            values={
                "note.n": "1",
                "note.sentence": "It runs long.",
                "note.control": "Set by: length",
            },
            open=opened,
        ),
        frame().columns_px[0],
        cuts(),
    )


def test_a_rail_is_a_note_twelve_px_above_its_rule() -> None:
    """`.rail{gap:12px}`: the note after the first is 12 px above its own rule."""
    parts = _rail(opened=False)
    rule = next(part for part in parts if part.type == "rule")
    assert rule.y_px == 12
    assert rule.w_px == frame().columns_px[0], "the rule spans the rail"


def test_the_first_note_of_a_rail_prints_no_rule() -> None:
    """`.lead-row .rail .note:first-child{border-top:0;padding-top:0}` — the opener's own note."""
    parts = _rail(opened=True)
    assert not [part for part in parts if part.type == "rule"]
    assert min(part.y_px for part in parts) == 0, "it starts at the rail's top, not 12 down"
