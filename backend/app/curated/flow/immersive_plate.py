"""Offer a source-ordered body picture as a spanning page before the pour.

The offer is one candidate, not a change to the editor's selected cut. The original
stream remains the fallback when the image was not selected or cannot fit whole.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .column_items import body_items
from .section_types import Section


def offer_plate(
    sections: Sequence[Section],
    facts: Mapping[str, ItemFacts],
    style: Style,
    cuts: Mapping[str, Cut],
    story: str,
    block_index: int,
    width_px: int,
    height_px: int,
    *,
    type_scale: TypeScale | None = None,
) -> tuple[Section, ...]:
    """Replace one selected body image with its measured full-width alternative.

    Split the stream at the image, not at a guessed page boundary. The ordinary pour
    remains responsible for page numbers, flow, reading order and downstream references.
    """
    item_facts = facts.get(story)
    if item_facts is None or not 0 <= block_index < len(item_facts.body):
        return tuple(sections)
    block = item_facts.body[block_index]
    if block.kind != "image" or block.picture is None:
        return tuple(sections)
    picture = next(
        (
            item
            for item in body_items(style, item_facts, cuts, width_px, type_scale=type_scale)
            if item.block_index == block_index and item.block_kind == "image"
        ),
        None,
    )
    if picture is None or picture.height_px > height_px or not picture.parts:
        return tuple(sections)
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
            before = replace(section, items=section.items[:index])
            plate = Section(
                name=section.name,
                section_id=section.section_id,
                items=(picture,),
                features=(story,),
                starts_page=True,
                air=True,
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
                plate,
                after,
                *((rest,) if rest.items else ()),
                *sections[position + 1 :],
            )
    return tuple(sections)
