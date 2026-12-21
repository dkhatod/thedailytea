"""The showroom: a followed topic prints in a room, and the room's ground is the day's own picture.

ADR-0134 §1.6 refuses a colour field behind the wire — "a colour field is a poster, not a room" —
and asks for the day's material instead: the page's own picture, laid past its frame at a quiet
opacity and toned to the Look's two inks. That is a block tree and a Look row, so these tests prove
the three things a reader would notice if they broke:

- a topic maps to a room by **data**, and a topic with no row takes the house Look;
- the ground covers the page and the wall of work stands on it, inset;
- the ground's quietness is a **field on the row**, not a constant in the renderer.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.measure.block_layout import render_primitives
from app.curated.styles import load_style
from tests.test_curated_board_route import _scene

STYLE = load_style()
CUTS = cuts_for(STYLE)
MEASURE = 646
ROOM_H = 900


def _layer():
    """The showroom page's one layer: the ground and the wall, as the style ships them."""
    return STYLE.blocks["showroom.room"].primitives[0].children[0].children[0]


def _ctx(count: int = 6) -> BlockContext:
    scene = _scene(count)
    _values, picture = scene.entry_scope(0) if scene.entry_scope is not None else ({}, None)
    return replace(scene, box_h_px=ROOM_H, picture=picture)


def _parts(ctx: BlockContext | None = None):
    return render_primitives(
        STYLE,
        [_layer()],
        ctx or _ctx(),
        MEASURE,
        CUTS,
        box=(0, 0, MEASURE, ROOM_H),
        findings=[],
    ).parts


def test_a_followed_topic_prints_in_the_room_its_row_states() -> None:
    """`World` is a room the reader walked into; a topic with no row says so and takes the house."""
    look, row = STYLE.look_for_topic("World")
    assert row == "showroom"
    assert look is not None and look.look_id == "showroom"
    assert look.board_preset == "wall", "the room prints a wall of work, from its Look"

    house, none = STYLE.look_for_topic("  spoRts ")
    assert none == "", "a topic with no room states the house, not a room it does not have"
    assert house is not None and house.look_id == STYLE.looks[0].look_id


def test_the_ground_covers_the_plate_and_the_wall_stands_on_it() -> None:
    """The room's margin is one number: the ground fills the plate, and every cell prints on it.

    The ground is the day's own picture enlarged past its frame (ADR-0134 §1.6), so it is a
    *field*: it takes the plate in both directions rather than its own aspect, and the stock shows
    only as the even margin a mounted print would have.
    """
    parts = _parts()
    pictures = [part for part in parts if part.type == "picture"]
    assert len(pictures) > 1, "the ground and the wall's own pictures"
    ground = pictures[0]
    inset = 28
    assert (ground.x_px, ground.y_px) == (0, 0), "a field is the page, not a plate inside it"
    assert (ground.w_px, ground.height_px) == (MEASURE, ROOM_H), (
        "the padding insets the words on the ground, never the ground itself"
    )
    for cell in pictures[1:]:
        assert cell.x_px >= inset, "a cell prints inside the room's margin"
        assert cell.x_px + cell.w_px <= MEASURE - inset
        assert cell.y_px + cell.height_px <= ROOM_H - inset


def test_the_grounds_quietness_is_a_row_and_not_a_constant() -> None:
    """Opacity and tone are the block's own fields: a designer moves them, the renderer does not."""
    ground = next(one for one in _layer().children if one.type == "picture")
    assert ground.picture_role == "ground"
    assert ground.opacity is not None and 0.0 < ground.opacity < 1.0
    assert ground.filter is not None and ground.filter.kind in (
        "duotone",
        "one_colour",
        "screentone",
        "noise",
    )
    assert ground.fill, "a ground that does not fill leaves a strip of stock at its edge"


def test_a_room_whose_look_the_style_never_states_is_refused_when_the_style_loads() -> None:
    """A topic pointed at a room the paper cannot print is a lie told before the first page."""
    from app.curated.contracts.style import Style

    document = STYLE.model_dump(by_alias=True)
    document["topic_looks"] = [{"topic": "world", "look": "harbour"}]
    with pytest.raises(ValueError, match="topic_looks"):
        Style.model_validate(document)
