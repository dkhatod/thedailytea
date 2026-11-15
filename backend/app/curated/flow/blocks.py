"""A style block, rendered: its tree of primitives, filled with one item's words, measured.

Plan §2.4: the procedure is code, its blocks are data. This module is the procedure's
smallest half — it walks a `Block`'s tree, fills the `{slot}` text from a `BlockContext`,
measures each part at the width it is given, and returns the parts a column or a page can
place. It decides no size, no colour and no spacing: the type roles, the palette slots and
the `glue` before each part all come from the style.

The height table in `docs/mockups/curated-edition/block-heights-static.json` is this
module's oracle: a block's rendered height is the browser's drawn height, within a pixel.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

from app.curated.contracts.common import Tone
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PrimitiveRole, TextLine
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut, break_lines

from .errors import FlowError

#: What one measured part of a block is.
PartType = Literal["text", "picture", "rule", "marks", "rows"]

#: The reader's role for a type role the style names. A role this table does not know
#: prints as `label`, which draws nothing smaller; a new role needs a new row here.
ROLE_BY_TYPE: dict[str, PrimitiveRole] = {
    "masthead": "masthead",
    "lead-title": "title",
    "feature-title": "title",
    "band-title": "title",
    "heading": "heading",
    "meta": "credit",
    "deck": "deck",
    "body": "body",
    "long-read-body": "body",
    "quote": "body",
    "quote-by": "credit",
    "label": "label",
    "section": "label",
    "group": "label",
    "picture-label": "label",
}

#: The palette slot a part draws in when the style names none (page kit §6).
TONE_BY_ROLE: dict[PrimitiveRole, Tone] = {
    "label": "accent",
    "note": "accent",
    "marks": "accent",
    "title": "ink",
    "heading": "ink",
    "credit": "ink",
    "deck": "ink",
    "body": "ink",
    "masthead": "ink",
    "picture": "ink",
    "rule": "ink",
    "row": "ink",
    "folio": "ink",
}

#: The slots a block's text may name, as one flat mapping, so a typo cannot print.
Slots = Mapping[str, str]


@dataclass(frozen=True)
class Part:
    """One measured part of a block, and the space the style puts above it."""

    type: PartType
    role: PrimitiveRole
    tone: Tone
    cut: str
    size_px: int
    line_px: int
    w_px: int
    height_px: int
    glue_px: int = 0
    group: int = 0
    lines: tuple[TextLine, ...] = ()
    alt: str | None = None


@dataclass(frozen=True)
class BlockContext:
    """What a block may print: the words, the item, and the rows a list part holds."""

    values: Slots = field(default_factory=dict)
    item: ItemFacts | None = None
    rows: Sequence[str] = ()


def render(
    style: Style, block_name: str, ctx: BlockContext, w_px: int, cuts: Mapping[str, Cut]
) -> list[Part]:
    """The block's parts in reading order, each measured at `w_px` (or its column of a row)."""
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no block `{block_name}`")
    counter = _Counter()
    return _parts(style, block.primitives, ctx, w_px, cuts, counter)


def height_of(parts: Sequence[Part]) -> int:
    """A block's height: its stacked parts add up, a row's parts stand side by side."""
    stack: dict[int, list[int]] = {}
    for part in parts:
        stack.setdefault(part.group, []).append(part.glue_px + part.height_px)
    return sum(max(group) for group in stack.values())


def leaves(primitives: Sequence[StylePrimitive]) -> Iterator[StylePrimitive]:
    """The primitives that draw something, in reading order, through stacks and rows."""
    for primitive in primitives:
        if primitive.type in ("stack", "row"):
            yield from leaves(primitive.children)
        else:
            yield primitive


def fill(text: str, slots: Slots) -> str:
    """Replace `{slot}` in a block's text, and refuse a slot nothing filled."""
    filled = text
    for name, value in slots.items():
        filled = filled.replace("{" + name + "}", value)
    if "{" in filled:
        raise FlowError(f"the block prints a slot nothing filled: {text!r}")
    return " ".join(filled.split())


class _Groups(Protocol):
    """Hands out group numbers, so `height_of` can tell a stack from a row."""

    def take(self) -> int: ...


@dataclass
class _Counter:
    """Names each stack level and row apart, so `height_of` can tell them apart."""

    next: int = 0

    def take(self) -> int:
        self.next += 1
        return self.next


def _parts(
    style: Style,
    primitives: Sequence[StylePrimitive],
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    counter: _Groups,
) -> list[Part]:
    out: list[Part] = []
    for primitive in primitives:
        if primitive.type == "stack":
            out.extend(_parts(style, primitive.children, ctx, w_px, cuts, counter))
        elif primitive.type == "row":
            out.extend(_row(style, primitive, ctx, w_px, cuts, counter))
        else:
            part = _leaf(style, primitive, ctx, w_px, cuts, counter.take())
            if part is not None:
                out.append(part)
    return out


def _row(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    counter: _Groups,
) -> list[Part]:
    """A row's children stand side by side: each takes an equal share of the width."""
    group = counter.take()
    share = w_px // max(len(primitive.children), 1)
    out: list[Part] = []
    for child in primitive.children:
        out.extend(_parts(style, [child], ctx, share, cuts, _Fixed(group)))
    return out


@dataclass
class _Fixed:
    """Hands out one group number only, so every part of a row stays in that row."""

    group: int

    def take(self) -> int:
        return self.group


def _leaf(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    group: int,
) -> Part | None:
    glue = primitive.glue.ideal_px if primitive.glue is not None else 0
    if primitive.type == "picture":
        return _picture(primitive, ctx, w_px, glue, group)
    if primitive.type == "rule":
        return Part("rule", "rule", "ink", "", 0, 0, w_px, 1, glue, group)
    if primitive.type == "marks":
        return Part("marks", "marks", "accent", "", 0, 0, w_px, 12, glue, group)
    if primitive.type == "rows":
        return _rows(style, primitive, ctx, w_px, glue, group)
    if primitive.type != "text":
        raise FlowError(f"a block may not print a `{primitive.type}` part")
    return _text(style, primitive, ctx, w_px, cuts, glue, group)


def _text(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    glue: int,
    group: int,
) -> Part | None:
    role_name = primitive.style or "body"
    spec = style.types.get(role_name)
    if spec is None:
        raise FlowError(f"the style has no type role `{role_name}`")
    cut_id = style.fonts[spec.cut].metrics_id
    words = fill(primitive.text or "", ctx.values)
    if not words:
        return None
    lines = break_lines(words, cuts[cut_id], spec.size_px, w_px)
    role = ROLE_BY_TYPE.get(role_name, "label")
    return Part(
        type="text",
        role=role,
        tone=primitive.tone or TONE_BY_ROLE[role],
        cut=cut_id,
        size_px=spec.size_px,
        line_px=spec.line_px,
        w_px=w_px,
        height_px=len(lines) * spec.line_px,
        glue_px=glue,
        group=group,
        lines=tuple(TextLine(text=line.text, width_px=_up(line.width_px)) for line in lines),
    )


def _rows(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    glue: int,
    group: int,
) -> Part | None:
    """A list part: one line a row, in the style's row role (page kit §5, a list)."""
    spec = style.types.get(primitive.style or "body") or style.types["body"]
    lines = tuple(TextLine(text=row, width_px=0) for row in ctx.rows)
    if not lines:
        return None
    return Part(
        type="rows",
        role="row",
        tone=primitive.tone or "ink",
        cut=style.fonts[spec.cut].metrics_id,
        size_px=spec.size_px,
        line_px=spec.line_px,
        w_px=w_px,
        height_px=len(lines) * spec.line_px,
        glue_px=glue,
        group=group,
        lines=lines,
    )


def _picture(
    primitive: StylePrimitive, ctx: BlockContext, w_px: int, glue: int, group: int
) -> Part | None:
    """A picture's box: the slot's width within the style's limits, at its own aspect."""
    picture = ctx.item.picture if ctx.item is not None else None
    if picture is None:
        return None
    width = min(w_px, primitive.max_px if primitive.max_px is not None else w_px)
    width = max(width, primitive.min_px or 0)
    if primitive.ideal_px is not None:
        width = min(width, primitive.ideal_px)
    shrink = _shrink(picture.aspect)
    if primitive.crop is not None:
        shrink *= 1 - primitive.crop
    return Part(
        type="picture",
        role="picture",
        tone=primitive.tone or "ink",
        cut="",
        size_px=0,
        line_px=0,
        w_px=width,
        height_px=round(width * shrink),
        glue_px=glue,
        group=group,
        alt=picture.label,
    )


def _shrink(aspect: str | None) -> float:
    """A shape's height over its width, from `"3:2"`. A picture without one is square."""
    if aspect is None:
        return 1.0
    across, down = (int(side) for side in aspect.split(":"))
    return down / across


def _up(width: float) -> int:
    """A measured width, rounded up: the box a line occupies (interface item 5)."""
    whole = int(width)
    return whole if whole == width else whole + 1
