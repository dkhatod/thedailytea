"""The lead's head, resolved from the style's block into placed, measured parts.

Page kit §7.2: a section's head is one box across every column, and it cannot break.
The head is the style's `lead-head` block — title, credit, deck, then the picture — so
this module reads the block's tree, fills the item's facts into its slots, measures
each part at the full content width, and hands the flow a list of parts with heights.
Nothing here invents a size: every type role, size, line and slot comes from the style.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PrimitiveRole, TextLine
from app.curated.contracts.style import Primitive as BlockPrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut, break_lines

from .errors import FlowError

#: The reader's role for a head part, from the type role the style names it with.
#: A type role this table does not know prints as `label`, which draws nothing smaller.
HEAD_ROLE: dict[str, PrimitiveRole] = {
    "masthead": "masthead",
    "lead-title": "title",
    "feature-title": "title",
    "band-title": "title",
    "meta": "credit",
    "deck": "deck",
}


@dataclass(frozen=True)
class HeadPart:
    """One measured part of a head: a run of lines, or a picture's box."""

    role: PrimitiveRole
    type_role: str
    cut: str
    size_px: int
    line_px: int
    w_px: int
    height_px: int
    lines: tuple[TextLine, ...] = ()
    alt: str | None = None


def head_parts(
    style: Style, block_name: str, facts: ItemFacts, cuts: Mapping[str, Cut], w_px: int
) -> list[HeadPart]:
    """The head block's parts, in reading order, each measured at `w_px`."""
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no head block `{block_name}`")
    parts: list[HeadPart] = []
    for primitive in leaves(block.primitives):
        if primitive.type == "picture":
            picture = _picture(primitive, facts, w_px)
            if picture:
                parts.append(picture)
        elif primitive.type == "text":
            text = _text(style, primitive, facts, cuts, w_px)
            if text:
                parts.append(text)
        else:
            raise FlowError(f"a head may print text or a picture, not `{primitive.type}`")
    return parts


def leaves(primitives: list[BlockPrimitive]) -> Iterator[BlockPrimitive]:
    """The primitives that draw something, in reading order, through stacks and rows."""
    for primitive in primitives:
        if primitive.type in ("stack", "row"):
            yield from leaves(primitive.children)
        else:
            yield primitive


def _text(
    style: Style,
    primitive: BlockPrimitive,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    w_px: int,
) -> HeadPart | None:
    """One text part: its slot filled, its lines set, its height counted in lines."""
    role_name = primitive.style or "body"
    spec = style.types.get(role_name)
    if spec is None:
        raise FlowError(f"the style has no type role `{role_name}`")
    cut_id = style.fonts[spec.cut].metrics_id
    words = fill_slots(style, facts, primitive.text or "")
    if not words:
        return None
    lines = break_lines(words, cuts[cut_id], spec.size_px, w_px)
    return HeadPart(
        role=HEAD_ROLE.get(role_name, "label"),
        type_role=role_name,
        cut=cut_id,
        size_px=spec.size_px,
        line_px=spec.line_px,
        w_px=w_px,
        height_px=len(lines) * spec.line_px,
        lines=tuple(TextLine(text=line.text, width_px=math.ceil(line.width_px)) for line in lines),
    )


def _picture(primitive: BlockPrimitive, facts: ItemFacts, w_px: int) -> HeadPart | None:
    """The picture's box: the slot's width within the style's limits, at its own aspect."""
    picture = facts.picture
    if picture is None:
        return None
    width = min(w_px, primitive.max_px if primitive.max_px is not None else w_px)
    width = max(width, primitive.min_px or 0)
    if primitive.ideal_px is not None:
        width = min(width, primitive.ideal_px)
    return HeadPart(
        role="picture",
        type_role="picture",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width,
        height_px=round(width * _shrink(picture.aspect)),
        alt=picture.label,
    )


def _shrink(aspect: str | None) -> float:
    """A shape's height over its width, from `"3:2"`. A picture without one is square."""
    if aspect is None:
        return 1.0
    across, down = (int(side) for side in aspect.split(":"))
    return down / across


def fill_slots(style: Style, facts: ItemFacts, text: str) -> str:
    """Fill `{item.…}` in a block's text with this item's facts, and normalise space."""
    filled = text
    for slot, value in _slots(style, facts).items():
        filled = filled.replace("{" + slot + "}", value)
    if "{" in filled:
        raise FlowError(f"the block prints a slot this flow cannot fill: {text!r}")
    return " ".join(filled.split())


def _slots(style: Style, facts: ItemFacts) -> dict[str, str]:
    """The values a block's text may name (page kit §5, "Needs")."""
    return {
        "item.title": facts.title,
        "item.creator": facts.creator.name,
        "item.outlet": facts.outlet or "",
        "item.deck": facts.deck or "",
        "item.series": facts.series or "",
        "item.length": length_label(style, facts),
    }


def length_label(style: Style, facts: ItemFacts) -> str:
    """`16 min read`, in the paper's own words for the unit (page kit §4)."""
    if facts.length is None:
        return ""
    words = style.labels.get(f"length.{facts.length.unit}", "{n}")
    return words.replace("{n}", str(facts.length.value))
