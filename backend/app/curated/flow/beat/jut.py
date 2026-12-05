"""The jut's stream operation: a picture the author placed claims the margin beside its column.

A jut adds no room and moves no text. The picture stays where the author placed it, at the
height it was measured, and its part states `bleed = outer`: the writer runs the box out to the
page edge the column stands against (`write.outer_edges`). On a two-column page the left column's
picture leaves by the left margin and the right column's by the right; on a phone's one column it
leaves by both and is a full-bleed band. A picture the stream does not hold is left as authored
(`None`): the layout changes, never the material by force (ADR-0121).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from ..section_types import Section


def apply_jut(
    sections: Sequence[Section], story: str, block_index: int
) -> tuple[Section, ...] | None:
    """The stream with the story's image block claiming its outer edge; `None` if it is absent."""
    for position, section in enumerate(sections):
        if section.pages is not None or section.groups:
            continue
        for index, item in enumerate(section.items):
            if (
                item.item_id != story
                or item.block_index != block_index
                or item.block_kind != "image"
                or not any(part.type == "picture" for part in item.parts)
            ):
                continue
            parts = tuple(
                replace(part, bleed=("outer",)) if part.type == "picture" else part
                for part in item.parts
            )
            items = (
                *section.items[:index],
                replace(item, parts=parts),
                *section.items[index + 1 :],
            )
            return (*sections[:position], replace(section, items=items), *sections[position + 1 :])
    return None
