"""The leaf's stream operation: the negotiated slot, applied to the stream before the pour.

The negotiation decides the slot by measured fit (`forms.leaf_takes_page`); this module
answers where the picture lands in the stream, and the pour owns pages as always:

- **the dedicated leaf** (v11 F, the door leaf) splits the stream at the picture, the
  way the plate does: the text run before stays, a page of the picture opens (`air`,
  `starts_page`, full content width), the story's continuation runs after. No page is
  left half-empty: the split is only offered when the still fills the page it takes;
- **the inline leaf** (v11 D, the reserved room) re-measures the picture at the content
  width, edge to edge, in the author's own place — the author places the picture, the
  layout states its span. The pour then puts it in the room the text run leaves: a room
  the picture fits, or a page of its own when the tail is too narrow. The room it
  takes is the style's `reserved_room_share`; the geometry carries the numbers the
  renderer reads.

The original stream is the fallback: an image that is not in the stream, or whose
picture cannot be re-measured at the span, is left where the author placed it. The
layout changes, never the material by force (ADR-0121).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..column_items import body_items
from ..section_types import Section


def apply_leaf(
    sections: Sequence[Section],
    facts: Mapping[str, ItemFacts],
    style: Style,
    cuts: Mapping[str, Cut],
    story: str,
    block_index: int,
    width_px: int,
    *,
    slot_kind: str = "inline",
    type_scale: TypeScale | None = None,
    stock_ground: str | None = None,
) -> tuple[Section, ...] | None:
    """Apply the negotiated leaf slot to the stream; `None` leaves the stream as built.

    `slot_kind` is the negotiation's fit answer (`dedicated` or `inline`); the caller
    read it from the decision's geometry, so this module never re-decides the fit.
    `stock_ground` is the room's measured colour, when the negotiation earned the dark
    room on this very leaf: the dedicated leaf's page takes it as its ground, and the
    pour writes it onto the page the leaf opens.
    """
    item_facts = facts.get(story)
    if item_facts is None or not 0 <= block_index < len(item_facts.body):
        return None
    block = item_facts.body[block_index]
    if block.kind != "image" or block.picture is None:
        return None
    picture = next(
        (
            item
            for item in body_items(style, item_facts, cuts, width_px, type_scale=type_scale)
            if item.block_index == block_index and item.block_kind == "image"
        ),
        None,
    )
    if picture is None or not picture.parts:
        return None
    for position, section in enumerate(sections):
        if section.pages is not None or section.groups:
            continue
        for index, item in enumerate(section.items):
            if (
                item.item_id != story
                or item.block_index != block_index
                or item.block_kind != "image"
            ):
                continue
            if slot_kind == "dedicated":
                before = replace(section, items=section.items[:index])
                leaf = Section(
                    name=section.name,
                    section_id=section.section_id,
                    items=(picture,),
                    features=(story,),
                    starts_page=True,
                    air=True,
                    stock=stock_ground is not None and slot_kind == "dedicated",
                    stock_ground=stock_ground if slot_kind == "dedicated" else None,
                    width_px=width_px,
                    desk_id=section.desk_id,
                )
                remaining = section.items[index + 1 :]
                boundary = next(
                    (
                        offset
                        for offset, following in enumerate(remaining)
                        if (following.item_id and following.item_id != story)
                        or any(part.item_id and part.item_id != story for part in following.parts)
                    ),
                    len(remaining),
                )
                after = replace(
                    section,
                    items=remaining[:boundary],
                    features=(story,),
                    head=(),
                    starts_page=True,
                    air=True,
                    finding=None,
                )
                rest = replace(
                    section,
                    items=remaining[boundary:],
                    head=(),
                    starts_page=True,
                    air=False,
                    finding=None,
                )
                return (
                    *sections[:position],
                    before,
                    leaf,
                    after,
                    *((rest,) if rest.items else ()),
                    *sections[position + 1 :],
                )
            # The inline leaf: the picture spans the content edge to edge, in place.
            updated = (*section.items[:index], picture, *section.items[index + 1 :])
            return (
                *sections[:position],
                replace(section, items=updated),
                *sections[position + 1 :],
            )
    return None
