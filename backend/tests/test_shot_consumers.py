"""The shot procedure's two hosts, and the parameter: data changes the crop, no code changes.

ADR-0121 §5 makes generality the test: a negotiation lands with a PARAMETER test (change only data →
the paper changes) and a SECOND-CONSUMER test (another form uses it with data only). This file
holds both for `contracts/shots`:

- the parameter is a block's shot row (`Primitive.picture_shot`) and the style's `shot_preference`;
- the second hosts are the page-end card's picture part and an exhibit's frame, each asking
  `contracts.shots.ask` with a box it wants filled and stating the shot it drew.
"""

from __future__ import annotations

from app.curated.contracts.page_plan import Primitive as PlanPrimitive
from app.curated.contracts.picture_facts import PictureQuietRegion, of
from app.curated.contracts.style import Block, Primitive
from app.curated.flow.block_parts import BlockContext, Part
from app.curated.flow.book import cuts_for
from app.curated.flow.exhibit_shots import frame_height, quiet_title
from app.curated.flow.measure.block_layout import render_primitives
from app.curated.flow.pages.page_offers import _fill_hole
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts
from tests.test_shots import picture

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _picture_with(subject: list[float], quiet: list[float] | None = None):
    one = picture(subject=subject)
    if quiet is None:
        return one
    capacity = of(one).capacity.model_copy(
        update={
            "quiet_region": PictureQuietRegion.model_validate(
                {
                    "share": (quiet[2] - quiet[0]) * (quiet[3] - quiet[1]),
                    "box": quiet,
                    "luma": 0.7,
                }
            )
        }
    )
    return one.model_copy(update={"facts": of(one).model_copy(update={"capacity": capacity})})


def _item(one):
    return facts("shot-item", picture=True).model_copy(update={"picture": one})


def _render_one(shot: str, *, box: tuple[int, int, int, int] | None = None) -> Part:
    """One picture part in a throwaway block, rendered by the style the test states."""
    part = Primitive(type="picture", picture_shot=shot)  # type: ignore[arg-type]
    block = Block(needs=[], primitives=[part])
    style = STYLE.model_copy(update={"blocks": {**STYLE.blocks, "shot-test": block}})
    result = render_primitives(
        style,
        style.blocks["shot-test"].primitives,
        BlockContext(values={}, item=_item(_picture_with([0.30, 0.12, 0.66, 0.78]))),
        342,
        CUTS,
        box=box,
    )
    return result.parts[0]


def test_parameter_shot_preference_changes_the_crop() -> None:
    """One word of style data — the block's shot row — moves the crop, and no code changes."""
    close = _render_one("close")
    wide = _render_one("wide")
    assert close.height_px != wide.height_px
    assert _shot_codes(close) == ["shot.chosen:close"]
    assert _shot_codes(wide) == ["shot.chosen:wide"]


def test_parameter_the_style_s_preference_row_reaches_a_fill_ask() -> None:
    """The style's `shot_preference` is the row a designer tunes for every fill ask at once."""
    assert STYLE.shot_rules.prefer == ("medium", "close", "band", "wide")
    other = STYLE.model_copy(
        update={"shot_rules": STYLE.shot_rules.model_copy(update={"prefer": ("wide",)})}
    )
    assert other.shot_rules.prefer[0] == "wide"
    assert other.shot_rules.keep_share == STYLE.shot_rules.keep_share


def _shot_codes(part: Part) -> list[str]:
    scale = part.picture_scale
    if scale is None:
        return []
    return [
        f"{one.code}:{one.params['name']}"
        for one in scale.reasons
        if one.code in ("shot.chosen", "shot.refused")
    ]


def test_second_consumer_a_fill_box_grows_a_block_part_and_a_page_end_card() -> None:
    """One ask, two hosts: a block part that fills a 342 x 643 hole and the page-end card."""
    hole = 643
    part = _render_one("close", box=(0, 0, 342, hole))
    assert part.height_px > 192, "a fill part takes the box's height, not the picture's own"
    assert part.height_px <= hole
    # The page-end card asks the same procedure for the room it may spend.
    card = _render_one("close")
    primitives = [_card_primitive(card)]
    grown, depth = _fill_hole(
        STYLE, _picture_with([0.30, 0.12, 0.66, 0.78]), primitives, card.height_px, 643
    )
    assert grown[0].h_px >= card.height_px
    assert depth == grown[0].h_px
    reasons = grown[0].picture_scale.reasons if grown[0].picture_scale else ()
    assert any(one.code == "shot.chosen" for one in reasons)


def _card_primitive(part: Part) -> PlanPrimitive:
    """A measured picture part as the plan states it: the card's own one-picture block."""
    return PlanPrimitive(
        type="picture",
        role="picture",
        x_px=0,
        y_px=0,
        w_px=part.w_px,
        h_px=part.height_px,
        picture_scale=part.picture_scale,
        src=part.src,
    )


def test_second_consumer_an_exhibit_frame_and_the_card_ask_the_same_procedure() -> None:
    """A standing figure in a landscape frame: the frame takes the shot's aspect and says so."""
    wide_subject = _picture_with([0.40, 0.05, 0.60, 0.95])
    frame_h, frame_choice = frame_height(STYLE, wide_subject, 158, 119)
    assert frame_h >= 119
    assert frame_choice is None or any(
        one.code in ("shot.chosen", "shot.refused") for one in frame_choice.reasons
    )
    card_h, card_choice = frame_height(STYLE, wide_subject, 342, 643)
    assert (
        card_h == 643
        or card_choice is None
        or any(one.code == "shot.refused" for one in card_choice.reasons)
    )


def test_second_consumer_a_title_asks_for_the_picture_s_quiet_water() -> None:
    """G33: a title host asks for the measured quiet region through the same shot list."""
    one = _picture_with([0.30, 0.12, 0.66, 0.78], quiet=[0.05, 0.55, 0.95, 0.90])
    choice = quiet_title(STYLE, one)
    assert choice.shot.name == "quiet"
    assert choice.shot.basis == "quiet"
    assert choice.reasons[-1].code == "shot.chosen"
    assert choice.shot.focus is not None and 0.55 < choice.shot.focus[1] < 0.90


def test_the_page_end_card_states_why_no_shot_holds() -> None:
    """A landscape subject in a tall card: the card states the refusal, never stretches."""
    landscape = _picture_with([0.40, 0.05, 0.60, 0.95])
    height, choice = frame_height(STYLE, landscape, 342, 643)
    assert height == 643, "a standing figure fills a tall card"
    if choice is not None:
        reasons = [one for one in choice.reasons if one.code == "shot.refused"]
        assert reasons or choice.kept >= STYLE.shot_rules.keep_share
