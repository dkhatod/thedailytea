"""The refusals a reader's page states, asserted by the code *and* the numbers in them.

The census (`backend/tests/test_reason_coverage.py`) reports per code what nothing asserts. The
five codes here were on its uncovered list and were chosen because a reader plausibly meets
them, not because they were cheap: a cut-out too small for the box it was asked for, a picture
the board refuses, the board running out of page, a spine longer than its room, and a plate page
with no item to draw.

Each test asserts the **code** and the **params that make it true**. The code is the sentence
the reader is shown; the params are the numbers in it, and a test that pins only the code would
pass on a refusal that states the wrong size. Each was proved by breaking the line that states
it and watching this file go red (the lane's report carries the five mutations).
"""

from __future__ import annotations

from app.curated.contracts.board import BoardBox, BoardEntry, BoardRules
from app.curated.contracts.desk_records import PlatePart, PlateSpec
from app.curated.contracts.facts import Picture
from app.curated.contracts.page_draw import ClipRow
from app.curated.contracts.picture_cutout import PictureCutout
from app.curated.contracts.picture_facts import PictureSubject, facts_for
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.flow import cuts_for
from app.curated.flow.block_parts import BlockContext
from app.curated.flow.draw import clip_of
from app.curated.flow.measure.block_layout import render_primitives
from app.curated.flow.plate_page import plate_page
from app.curated.flow.settle.pack_board import pack_page
from app.curated.styles import load_style

from .curated_editor_fixtures import facts, picture_of

#: The board's page: the shipped board box, so the refusal is measured on the real measure.
BOARD_BOX = BoardBox(w=646, h=963)


def _picture_with_mask(mask: str = "AAAA") -> Picture:
    """A fixture picture whose measured facts state a subject mask, as ingest would leave it."""
    picture = picture_of(facts("i1", picture=True))
    measured = facts_for(url=picture.url)
    subject = PictureSubject(box=(0.1, 0.1, 0.9, 0.9), source="subject.mask.u2netp", mask=mask)
    capacity = measured.capacity.model_copy(update={"subject": subject})
    return picture.model_copy(update={"facts": measured.model_copy(update={"capacity": capacity})})


def test_a_mask_that_holds_less_than_the_box_states_clip_mask_too_small() -> None:
    """The refused clip states the hold it measured, the size asked for, and which clip it was."""
    style = load_style()
    clip, reason = clip_of(ClipRow(by="mask"), _picture_with_mask(), 400, style)

    assert clip is None, "a mask that cannot hold the box must not be drawn at the size asked"
    assert reason is not None
    assert reason.code == "clip.mask_too_small"
    assert reason.params == {"holds_px": 256, "need_px": 400, "clip": "mask"}


def test_a_cutout_that_holds_less_than_the_box_states_its_own_hold() -> None:
    """The cut-out's own `holds_px` is the number in the refusal, not the mask's legacy hold."""
    style = load_style()
    picture = _picture_with_mask()
    cutout = facts_for(url=picture.url).cutout
    offer = PictureCutout(
        url="/cutouts/held.webp",
        model="birefnet-portrait",
        kind="portrait",
        px_w=800,
        px_h=1200,
        holds_px=300,
    )
    assert cutout is None, "the fixture states no cut-out until this test gives it one"
    facts_with_offer = picture.facts.model_copy(update={"cutout": offer})
    picture = picture.model_copy(update={"facts": facts_with_offer})

    clip, reason = clip_of(ClipRow(by="cutout"), picture, 400, style)

    assert clip is None
    assert reason is not None
    assert reason.code == "clip.mask_too_small"
    assert reason.params == {"holds_px": 300, "need_px": 400, "clip": "cutout"}


def test_a_picture_the_board_cannot_print_states_board_unplaced_and_why() -> None:
    """A board is a picture shelf: no picture, or pixels that never hold a cell, both say why."""
    rules = BoardRules()
    pixelless = BoardEntry(item_id="no-picture", order=1, aspect=None)
    speck = BoardEntry(item_id="speck", order=2, aspect=2.0, ceiling_w=max(1, rules.min_cell_w - 1))

    plan = pack_page((pixelless, speck), BOARD_BOX, rules)

    refused = {reason.params["item"]: reason for reason in plan.reasons}
    assert refused["no-picture"].code == "board.unplaced"
    assert refused["no-picture"].params == {"item": "no-picture", "why": "no_picture"}
    assert refused["speck"].code == "board.unplaced"
    assert refused["speck"].params == {"item": "speck", "why": "upscale"}
    assert plan.rest == (), "a refused picture is not offered to the next page either"
    assert [gap.item_id for gap in plan.gaps] == ["no-picture", "speck"]


def test_a_board_that_runs_out_of_page_states_board_page_full() -> None:
    """The page states the item the rest continues from, so no picture leaves the board silently."""
    crowded = tuple(
        BoardEntry(item_id=f"i{order}", order=order, aspect=1.5, blocks={100: 40, 646: 90})
        for order in range(1, 6)
    )

    plan = pack_page(crowded, BoardBox(w=646, h=260))

    full = [reason for reason in plan.reasons if reason.code == "board.page_full"]
    assert len(full) == 1, [reason.code for reason in plan.reasons]
    assert plan.rest, "a full board continues its material on the next page"
    assert full[0].params == {"item": plan.rest[0], "bottom_px": plan.bottom_px}
    assert plan.cells, "the board printed the bands it could before it ran out"


def test_a_spine_longer_than_its_room_states_typeset_vertical_overflow() -> None:
    """The reason states the glyphs, the room and the line: enough to re-measure the refusal."""
    style = load_style()
    words = "薬屋のひとりごと第3期は今日も面白い"
    spine = StylePrimitive.model_validate(
        {"type": "text", "style": "diptych.spine", "text": words, "writing_mode": "vertical"}
    )

    result = render_primitives(
        style, [spine], BlockContext(values={}), 200, cuts_for(style), box=(0, 0, 200, 40)
    )

    overflow = [one for one in result.findings if one.code == "typeset.vertical_overflow"]
    assert len(overflow) == 1, [one.code for one in result.findings]
    params = overflow[0].params
    glyphs, line_px, room_px = params["glyphs"], params["line_px"], params["room_px"]
    assert isinstance(glyphs, int) and isinstance(line_px, int) and isinstance(room_px, int)
    assert glyphs == len(words), "one glyph per line: the count is the run's length"
    assert room_px == 40
    assert glyphs * line_px > room_px, (
        "the stated numbers are the overflow: the run is taller than its room"
    )


def test_a_plate_with_no_item_states_plate_unavailable_and_why() -> None:
    """A plate is one page about one thing: with no material it says so and the page falls back."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    part = PlatePart(box={"a4": (74, 104, 646, 400)}, primitives=({"type": "text", "text": "x"},))

    plate = plate_page(
        style,
        {},
        (),
        spec=PlateSpec(parts=(part,)),
        frame=frame,
        cuts=cuts_for(style),
        desk_id="atelier",
    )

    assert plate.primitives == [], "a plate with no item draws nothing"
    assert [one.code for one in plate.reasons] == ["plate.unavailable"]
    assert plate.reasons[0].params == {"desk": "atelier", "items": 0, "direction": False}
