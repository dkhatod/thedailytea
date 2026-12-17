"""A feature's head, and the notes it stands beside: the lead's rail, and a section's head.

Page kit §5 gives a head one job and a note another, and §7.2 puts the lead's notes *beside*
its picture. `flow.js` draws that with `.lead-row` (a flex row: the picture at its aspect's
width, the rail in what is left, 34 px away) and stacks the rest of a head as one block. This
module is that drawing: it picks the lead's picture block by the picture's shape, renders a
head's parts with the slots a feature adds (`previously`), and lays the rail's notes out.

It chooses no size: the picture's base, its ceiling, the note's rule and the 12 px between
two notes come from the style's blocks; the rail's distance from the picture is the frame's
own gutter, because a block's row cannot hold a picture that the edition's scale moves.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.editorial import Feature
from app.curated.contracts.facts import ItemFacts, Picture, PictureBand
from app.curated.contracts.frame import A4_SCALE
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_layout import height_of, render
from .blocks import BlockContext, Part, Slots
from .columns import Item
from .errors import FlowError
from .furniture.words import previously_words
from .picture_width import aspect_of
from .pieces import block_item

#: A rail narrower than this is no rail: the notes open the stream instead (the phone frame).
RAIL_MIN_PX = 80


@dataclass(frozen=True)
class Note:
    """One reason, as the paper prints it: its number, its sentence, and its control."""

    n: int
    item_id: str
    sentence: str
    control: str


def head_parts(
    style: Style,
    cuts: Mapping[str, Cut],
    block_name: str | None,
    item: ItemFacts,
    *,
    width_px: int,
    feature: Feature | None = None,
    scale: float = 0.0,
    values: Slots | None = None,
    picture: Picture | None = None,
    picture_stated: bool = False,
    type_scale: TypeScale | None = None,
    picture_span_px: int | None = None,
) -> list[Part]:
    """A section's head block, rendered at the width it spans.

    A head that belongs to one feature carries that feature's slots too, so an episode's head
    prints its `previously` line as `flow.js`'s `words()` does for every head.
    """
    if block_name is None:
        raise FlowError("the section has no head block")
    slots = dict(values or {})
    if feature is not None:
        slots.update(previously_words(style, item, feature.reasons))
    parts = render(
        style,
        block_name,
        BlockContext(
            values=slots,
            item=item,
            scale=scale,
            picture=picture,
            picture_stated=picture_stated,
            type_scale=type_scale or A4_SCALE,
            picture_span_px=picture_span_px,
        ),
        width_px,
        cuts,
    )
    # The head prints this item, and its title is how a reader opens the story: the title
    # states the item a press on it opens. It does not claim the item as a *print*: `item_id`
    # says which piece a primitive belongs to, and the critic reads a page's pieces by it
    # (`critic.piece.blocks_of`), so naming the head there moved a real day's route on
    # 7 Dec 2026. A title that opens a story is `open_item_id`, the same distinction
    # `picture_item_id` makes for a picture.
    return [
        replace(part, open_item_id=part.open_item_id or item.item_id)
        if part.role == "title"
        else part
        for part in parts
    ]


def lead_head(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    notes: Sequence[Note],
    *,
    block_name: str | None,
    values: Slots,
    width_px: int,
    gutter_px: int,
    scale: float,
    opener_picture: Picture | None = None,
    picture_stated: bool = False,
    type_scale: TypeScale | None = None,
    picture_span_px: int | None = None,
) -> tuple[list[Part], bool]:
    """The lead's head, with its notes beside the picture when the picture leaves them room.

    `flow.js`'s `leadHead`: the picture's width is its aspect's (a portrait lead is narrower
    than a wide one), the rail takes what is left 34 px away, and the head is as tall as the
    taller of the two. The rail's parts stand in the head, so the head's height - and with it
    where the body starts - comes from `height_of` like any other block's.
    """
    block = lead_block(style, item, block_name)
    head = head_parts(
        style,
        cuts,
        block,
        item,
        width_px=width_px,
        scale=scale,
        values=values,
        picture=opener_picture,
        picture_stated=picture_stated,
        type_scale=type_scale,
        picture_span_px=picture_span_px,
    )
    picture = next((part for part in head if part.type == "picture"), None)
    if picture is None or not notes:
        return head, False
    x_px = picture.x_px + picture.w_px + gutter_px
    width = width_px - (picture.w_px + gutter_px)
    if width < RAIL_MIN_PX:
        return head, False
    railed = [
        replace(part, x_px=x_px + part.x_px, y_px=picture.y_px + part.y_px)
        for part in rail(style, cuts, notes, width)
    ]
    return [*head, *railed], True


def lead_block(style: Style, item: ItemFacts, block_name: str | None) -> str:
    """The head block the lead's picture's shape asks for (flow.js's `leadHead` base).

    `r = height / width`: taller than wide takes the tall block (a 230 px picture), square the
    square one (290), and everything else the wide one (352). The block names the base and the
    picture's slot; the edition's scale still moves it by a quarter a step.
    """
    picture = item.picture
    if picture is None:
        return block_name or "lead-head"
    # The one shape fact decides the block (DK0471): a portrait takes the tall block, a
    # square the square one, everything else the wide one. A picture built before the fact
    # existed falls back to the style's row for its kind, as an unsized picture must (§5a).
    stated_shape = of(picture).capacity.shape
    band = stated_shape.band if stated_shape is not None else None
    if band is None:
        shape = aspect_of(style, picture)
        across, down = (int(side) for side in shape.split(":"))
        if down > across:
            band = PictureBand.PORTRAIT
        elif down == across:
            band = PictureBand.SQUARE
        else:
            band = PictureBand.LANDSCAPE
    for name in ("lead-head-tall", "lead-head-square", block_name):
        if name in style.blocks:
            if name == "lead-head-tall" and band is not PictureBand.PORTRAIT:
                continue
            if name == "lead-head-square" and band is not PictureBand.SQUARE:
                continue
            return name
    return block_name or "lead-head"


def rail_beside(
    style: Style,
    cuts: Mapping[str, Cut],
    head: Sequence[Part],
    notes: Sequence[Note],
    *,
    width_px: int,
    gutter_px: int,
) -> tuple[list[Part], bool]:
    """A wide head's notes, in its right column under its words (`flow.js`'s `wideHead`).

    A feature notice is `picture | words, tracks, notes`: the picture is the left column and
    everything a reader reads is the right one, the notes stacked from the bottom of the words
    one gutter from the picture. The head is then as tall as the taller column. Returns the
    head and whether the notes went into it; a notice with no picture keeps them as items.
    """
    picture = next((part for part in head if part.type == "picture"), None)
    if picture is None or not notes:
        return list(head), False
    x_px = picture.x_px + picture.w_px + gutter_px
    width = width_px - x_px
    if width < RAIL_MIN_PX:
        return list(head), False
    right = [part for part in head if part.x_px >= x_px]
    top = max((part.y_px + part.height_px for part in right), default=picture.y_px)
    placed = [
        replace(part, x_px=x_px + part.x_px, y_px=top + part.y_px)
        for part in rail(style, cuts, notes, width)
    ]
    return [*head, *placed], True


def rail(style: Style, cuts: Mapping[str, Cut], notes: Sequence[Note], width_px: int) -> list[Part]:
    """The notes as one rail: each note's own rule and 12 px, the first with neither.

    `block lead-rail` prints one note; `open` drops the top rule and the space above it for the
    note that opens the rail (§7.3). Each note carries its number once, so the plan and the
    parity rig count one note once.
    """
    out: list[Part] = []
    y = 0
    for index, note in enumerate(notes):
        parts = render(
            style,
            "lead-rail",
            BlockContext(
                values={
                    "note.n": str(note.n),
                    "note.sentence": note.sentence,
                    "note.control": note.control,
                },
                open=index == 0,
            ),
            width_px,
            cuts,
        )
        for number, part in enumerate(parts):
            out.append(
                replace(
                    part,
                    y_px=y + part.y_px,
                    item_id=note.item_id,
                    group_id=f"note:{note.n}",
                    note_n=note.n if number == 0 else None,
                )
            )
        y += height_of(parts)
    return out


def note_item(style: Style, cuts: Mapping[str, Cut], width_px: int, note: Note) -> Item:
    """One note as a column item, for a feature whose notes stand after it (§5 margin note)."""
    return block_item(
        style,
        "margin-note",
        {
            "note.n": str(note.n),
            "note.sentence": note.sentence,
            "note.control": note.control,
        },
        width_px,
        cuts,
        item_id=note.item_id,
        group_id=f"note:{note.n}",
        note_n=note.n,
    )
