"""The screening still: a video's own still, drawn at most as wide as its own pixels.

OakNova's pixel-guard ruling (03:15 UTC): the video-lead cover may draw its still at a size its
pixels support, framed as a screening still with the running time, so a watching day still leads
with its video. The AD refused a 320 x 180 still blown up to the cover's 646 px plate.

The form is `covers.json`'s `cover-lead-video-still`; the clamp is the `detail` role's style
tolerance and `flow.picture_width.picture_width`. This file is those two things' falsifiers, kept
apart from the covers file's own concern (the day's shape chooses the cover).
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.contracts.style import Primitive
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.column_items import item_words
from app.curated.flow.measure.block_layout import render
from app.curated.flow.picture_width import picture_width
from app.curated.styles import load_style
from tests.curated_critic_fixture import facts_of
from tests.curated_picture_fixtures import stated_picture

#: A video still's own pixels: smaller than the cover's 646 px plate, so the form must not
#: blow it up (the AD rejected a 320 x 180 still drawn at 1008 px).
STILL_PX_W, STILL_PX_H = 320, 180


def _still_facts() -> dict[str, ItemFacts]:
    """A video lead whose own still states 320 x 180 pixels and whose own length is stated."""
    facts = facts_of("lead-1", kind="video", minutes=44)
    return {
        "lead-1": facts.model_copy(
            update={
                "picture": stated_picture(
                    kind="photograph",
                    url="https://images.example.com/still.jpg",
                    capacity=PictureCapacity(
                        px_w=STILL_PX_W,
                        px_h=STILL_PX_H,
                        sharpness=0.6,
                        contrast=0.5,
                    ),
                )
            }
        )
    }


def _render_cover_block(block_id: str) -> list[Any]:
    """One cover block, rendered on the video lead at the A4 frame's own measure."""

    style = load_style()
    facts = _still_facts()["lead-1"]
    frame = next(one for one in style.frames if one.frame_id == "a4")
    return render(
        style,
        block_id,
        BlockContext(values=item_words(style, facts), item=facts),
        frame.content_px,
        cuts_for(style),
    )


def test_a_screening_still_never_draws_wider_than_its_own_pixels() -> None:
    """The pixel guard's form: a picture at most as wide as the pixels it has.

    An upscaled still is soft letterboxed mush on the reader's cover; the form states a
    ceiling of the picture's own `px_w`, so the plate draws 320 px and its own aspect holds
    (180 px tall), and a still with the pixels the plate wants still fills the plate.
    """

    style = load_style()
    facts = _still_facts()["lead-1"]
    block = style.blocks["cover-lead-video-still"]
    primitive = next(
        part for part in _parts(block.primitives) if getattr(part, "type", None) == "picture"
    )
    frame = next(one for one in style.frames if one.frame_id == "a4")
    drawn = picture_width(
        style,
        primitive,
        BlockContext(values=item_words(style, facts), item=facts),
        frame.content_px,
    )
    assert drawn == STILL_PX_W, f"the still's own {STILL_PX_W} px, not {drawn}"

    parts = [
        part
        for part in render(
            style,
            "cover-lead-video-still",
            BlockContext(values=item_words(style, facts), item=facts),
            frame.content_px,
            cuts_for(style),
        )
        if part.type == "picture"
    ]
    assert len(parts) == 1, "the form draws the still once"
    assert (parts[0].w_px, parts[0].height_px) == (STILL_PX_W, STILL_PX_H), "its own aspect holds"


def test_a_body_marquee_still_is_not_upscaled_and_states_its_scale() -> None:
    """The native ceiling is a rule of every picture, not one cover primitive.

    The body's `watch-marquee` asks for a 646 px plate. A 320 px still must be inset at
    its own size, and the measured part must state the scale it drew (design §15 rule 6).
    """

    parts = [part for part in _render_cover_block("watch-marquee") if part.type == "picture"]
    assert len(parts) == 1, "the marquee draws its one still"
    assert parts[0].w_px <= STILL_PX_W, f"the still's own {STILL_PX_W} px, not {parts[0].w_px}"
    scale = getattr(parts[0], "picture_scale", None)
    assert scale is not None, "a placed picture states its scale"
    assert scale.factor <= 1.0 and scale.basis == "css_px", scale


def test_a_still_with_the_pixels_fills_the_plate() -> None:
    """The ceiling is the picture's, not the form's: a big still still fills the cover plate."""

    style = load_style()
    facts = facts_of("lead-1", kind="video", minutes=44)
    big = facts.model_copy(
        update={
            "picture": stated_picture(
                kind="photograph",
                url="https://images.example.com/big.jpg",
                capacity=PictureCapacity(
                    px_w=2400,
                    px_h=1350,
                    sharpness=0.8,
                    contrast=0.6,
                ),
            )
        }
    )
    block = style.blocks["cover-lead-video-still"]
    primitive = next(
        part for part in _parts(block.primitives) if getattr(part, "type", None) == "picture"
    )
    frame = next(one for one in style.frames if one.frame_id == "a4")

    drawn = picture_width(
        style, primitive, BlockContext(values=item_words(style, big), item=big), frame.content_px
    )
    assert drawn == primitive.max_px, f"the plate's {primitive.max_px} px, not {drawn}"


def test_the_screening_still_form_states_the_still_and_its_running_time() -> None:
    """The form is data: a framed still at most its own pixels, and the video's own length."""
    style = load_style()
    block = style.blocks["cover-lead-video-still"]
    assert set(block.needs) >= {"picture", "title", "length"}, block.needs
    text = " ".join(part.text for part in _parts(block.primitives) if getattr(part, "text", None))
    assert "{item.length}" in text, "the running time is the item's own stated length"
    drawn = _render_cover_block("cover-lead-video-still")
    printed = " ".join(line.text for part in drawn for line in getattr(part, "lines", []))
    assert "44 min" in printed, printed


def _parts(primitives: list[Primitive]) -> list[Primitive]:
    """Every primitive of a block, flattened: a form states parts inside stacks and rows."""
    flat: list[Primitive] = []
    for primitive in primitives:
        flat.append(primitive)
        flat.extend(_parts(primitive.children))
    return flat
