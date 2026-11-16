"""The lead opener's style data: the picture by its shape, and the rail beside it (§5, §5a).

`flow.js`'s `leadHead` prints the lead's words and then a row under them: the picture on the
left and the margin notes in a rail on the right. The numbers are the style's, not the
composer's — the picture starts at 352 px when wide, 290 when square and 230 when tall, and
moves a quarter of itself each edition scale step; the row sits 24 px under the deck; a note
in a rail is 12 px above its rule, and the first note of a rail prints no rule at all
(`edition.html` `.lead-row`, `.rail`).

Placing the rail is `sections`'s (page kit §7.2). This file pins the data it reads, so a
number that moves in `blocks.json` fails here and not on a page.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import pytest

from app.curated.contracts.facts import ItemFacts
from app.curated.flow.blocks import BlockContext, Part, render
from app.curated.flow.pieces import item_words
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import load_facts

#: The block that draws the lead's head for a picture of each shape, and its drawn width.
#: `flow.js`: `base = r > 1 ? 230 : r === 1 ? 290 : 352`, where `r` is height over width.
SHAPES = {
    "lead-head": (352, "3:2"),
    "lead-head-square": (290, "1:1"),
    "lead-head-tall": (230, "2:3"),
}


@cache
def style() -> Any:
    return load_style()


@cache
def frame() -> Any:
    return next(a_frame for a_frame in style().frames if a_frame.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style().fonts.values()}


def _item(aspect: str) -> ItemFacts:
    """A real item with a picture of `aspect`, so the block draws a picture."""
    return next(
        item
        for item in load_facts().values()
        if item.picture is not None and item.picture.aspect == aspect
    )


def _head(block: str, aspect: str, scale: float = 0.0) -> list[Part]:
    item = _item(aspect)
    return render(
        style(),
        block,
        BlockContext(values=item_words(style(), item), item=item, scale=scale),
        frame().content_px,
        cuts(),
    )


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_the_lead_s_picture_starts_at_the_width_its_shape_gives_it(
    block: str, shape: tuple[int, str]
) -> None:
    """§5a: 352 px when wide, 290 when square, 230 when tall, and 24 px under the deck."""
    base, aspect = shape
    parts = _head(block, aspect)
    picture = next(part for part in parts if part.type == "picture")
    assert picture.w_px == base
    words = max(
        (part for part in parts if part.type == "text"), key=lambda part: part.y_px + part.height_px
    )
    assert picture.y_px - (words.y_px + words.height_px) == 24, "`.lead-row{margin-top:24px}`"


@pytest.mark.parametrize(("block", "shape"), SHAPES.items(), ids=SHAPES.keys())
def test_the_lead_s_picture_moves_a_quarter_each_scale_step(
    block: str, shape: tuple[int, str]
) -> None:
    """§7.5 step 3 in the lead's own head: `base * (1 + 0.25 * g)`, inside the 430 px cap."""
    base, aspect = shape

    def width(scale: float) -> int:
        return next(part.w_px for part in _head(block, aspect, scale) if part.type == "picture")

    assert width(0.5) == round(base * 1.125)
    assert width(-0.5) == round(base * 0.875)
    assert width(1) == min(round(base * 1.25), 430)
    assert width(-1) == round(base * 0.75), "a quarter narrower, and no narrower (§5a)"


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
