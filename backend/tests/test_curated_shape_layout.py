"""Falsifiers for the page-shape solve: the rows, the overlays, and the room they take."""

from __future__ import annotations

from app.curated.contracts.block_language import Block, Primitive
from app.curated.flow.shape_layout import solve


def _region(region_id: str, height: dict[str, object], **slots: object) -> Primitive:
    return Primitive.model_validate(
        {
            "type": "region",
            "id": region_id,
            "height": height,
            "children": [{"type": "text", "style": "title"}],
            **slots,
        }
    )


def test_an_overlay_row_takes_no_room_and_is_solved_last() -> None:
    """A crossing mass is drawn over the page, so it never shortens the rows beneath it.

    r7's numeral starts inside the hero and its ink falls past the hero's foot; the row
    that carries it must not push the bands down, and it must be placed after them.
    """
    rows = solve(
        [
            _region("figure", {"native": True}),
            _region("numeral", {"native": True}, overlay=True),
            _region("title", {"native": True}),
        ],
        (0, 0, 794, 1043),
        0,
        {0: 563, 1: 300, 2: 72},
        [],
        frame_id="a4",
    )
    assert [row.region.id for row in rows] == ["figure", "title"]
    assert [row.y_px for row in rows] == [0, 563]
    assert rows[1].y_px + rows[1].h_px == 635


def test_a_short_page_states_its_air_and_a_share_takes_the_rest() -> None:
    """The solve's two rules: air with no fill region is a stated reason, a fill takes it."""
    findings: list = []
    rows = solve(
        [_region("a", {"native": True}), _region("b", {"native": True})],
        (0, 0, 794, 1043),
        0,
        {0: 400, 1: 200},
        findings,
        frame_id="a4",
    )
    assert [row.h_px for row in rows] == [400, 200]
    assert findings and findings[0].code == "fit.shape_short"
    assert findings[0].params["px"] == 443

    rows = solve(
        [_region("a", {"native": True}), _region("b", {"fill": 1})],
        (0, 0, 794, 1043),
        0,
        {0: 400, 1: 0},
        [],
        frame_id="a4",
    )
    assert rows[1].h_px == 643


def test_a_display_cell_walks_its_fit_ladder_until_the_title_fits() -> None:
    """r7's marquee title steps down a ladder instead of being cut or overflowing.

    The cell states `sizes` and a line cap; the compiler keeps the first size whose words
    fit the cap at the box's measure. A long title at the first rung takes more lines than
    the cap, so it lands on a smaller rung — measured, not guessed.
    """
    from app.curated.contracts.style import TypeSpec
    from app.curated.flow.block_layout import render
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.book import cuts_for
    from app.curated.styles import load_style

    style = load_style()
    title = "The Apothecary Diaries Season 3"
    ladder = TypeSpec(
        cut="fraunces-600-opsz44",
        size_px=52,
        line_px=56,
        sizes=(52, 46, 40),
        lines=3,
    )
    style = style.model_copy(
        update={
            "types": {**style.types, "ladder-title": ladder},
            "blocks": {
                **style.blocks,
                "ladder-test": Block(
                    primitives=[Primitive(type="text", style="ladder-title", text=title)]
                ),
            },
        }
    )
    parts = render(style, "ladder-test", BlockContext(values={}), 317, cuts_for(style))
    assert parts, "the ladder dropped the title"
    part = parts[0]
    assert len(part.lines) <= 3
    assert part.size_px is not None and part.size_px < 52


def test_a_repeat_places_one_cell_per_entry_and_states_what_it_cannot_fit() -> None:
    """The marquee's bands: one cell per show, `max_rows` on this page, the rest stated.

    A repeat never paginates — it says `fit.repeat_overflow` with the count it could not
    stand, and each cell takes its own entry's words (no mode flag, no index arithmetic in
    the page).
    """
    from app.curated.flow.block_layout import render_primitives
    from app.curated.flow.blocks import BlockContext
    from app.curated.flow.book import cuts_for
    from app.curated.styles import load_style

    style = load_style()
    band = Primitive.model_validate(
        {
            "type": "stack",
            "children": [{"type": "text", "style": "diptych.title", "text": "{entry.series}"}],
        }
    )
    repeat = Primitive.model_validate(
        {
            "type": "repeat",
            "of": "entries",
            "cells": 1,
            "max_rows": 2,
            "row_gap_px": 10,
            "entry": 1,
            "children": [band],
        }
    )
    values = {
        0: {"entry.series": "Hero"},
        1: {"entry.series": "One"},
        2: {"entry.series": "Two"},
        3: {"entry.series": "Three"},
    }
    ctx = BlockContext(
        values=values[0],
        entry_count=4,
        entry_scope=lambda index: (values[index], None),
    )
    result = render_primitives(style, [repeat], ctx, 300, cuts_for(style))
    printed = [line.text for part in result.parts for line in part.lines]
    assert printed == ["One", "Two"], printed
    assert [part.y_px for part in result.parts] == [0, 40]
    codes = [reason.code for reason in result.findings]
    assert codes == ["fit.repeat_overflow"], codes
    assert result.findings[0].params == {"rows": 3, "cells": 1, "unplaced": 1}
