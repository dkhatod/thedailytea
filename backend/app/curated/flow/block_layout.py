"""Compose block primitives into measured layouts."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from .blocks import BlockContext, Part, leaf, marks, picture_width
from .errors import FlowError
from .leadfit import LEAD_HEAD_BLOCKS, fit_lead_head
from .marks import marks_width

#: A width no line reaches, so a flow child is measured at the width of its own words.
_NATURAL_PX = 10_000


@fit_lead_head
def render(
    style: Style, block_name: str, ctx: BlockContext, w_px: int, cuts: Mapping[str, Cut]
) -> list[Part]:
    """The block's parts in reading order, each measured at `w_px` (or its column of a row)."""
    if block_name in LEAD_HEAD_BLOCKS:
        ctx = replace(ctx, omit_empty_deck_gap=True)
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no block `{block_name}`")
    findings: list[Reason] = []
    parts, _ = _place(style, block.primitives, ctx, w_px, cuts, 0, 0, findings)
    if findings and not any(part.finding is not None for part in parts):
        # The part that could not fill its slot printed nothing (its words were all slots), so
        # the reason rides the block's first part: the page still says what it could not print.
        parts = [replace(parts[0], finding=findings[0]), *parts[1:]] if parts else parts
    return _opened(parts) if ctx.open else parts


def height_of(parts: Sequence[Part]) -> int:
    """A block's height: the deepest bottom any of its parts reaches."""
    return max((part.y_px + part.height_px for part in parts), default=0)


def leaves(primitives: Sequence[StylePrimitive]) -> Iterator[StylePrimitive]:
    """The primitives that draw something, in reading order, through stacks and rows."""
    for primitive in primitives:
        if primitive.type in ("stack", "row", "flow"):
            yield from leaves(primitive.children)
        else:
            yield primitive


def _place(
    style: Style,
    primitives: Sequence[StylePrimitive],
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """Lay a run of primitives out at (x, y): its parts, and the height it advances.

    A stack puts each child under the one before it; a row puts them side by side on one
    line; a flow puts them side by side and starts a new line when the next one will not
    fit (page kit §5's pairing line). Each part's `y_px` is where it is drawn, so a page
    never has to re-derive the layout `height_of` already used.
    """
    out: list[Part] = []
    advance = 0
    for primitive in primitives:
        glue = _glue(primitive)
        top = y_px + advance + glue
        if primitive.type == "stack":
            parts, height = _place(style, primitive.children, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "row":
            parts, height = _row(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "flow":
            parts, height = _flow(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        else:
            part = leaf(style, primitive, ctx, w_px, cuts, glue, findings)
            if part is None:
                # A part that printed nothing still states where the next one starts: the
                # glue is the space between its neighbours, not the part's own height. Keeping
                # it is what holds the style's 12 px under a column picture when the source
                # states no series (the owner's r9 pp14-15: picture bottom met the title at 0).
                if not (ctx.omit_empty_deck_gap and primitive.text == "{item.deck}"):
                    advance += glue
                continue
            parts = [replace(part, x_px=x_px, y_px=top)]
            height = part.height_px
        out.extend(parts)
        advance += glue + height
    return out, advance


def _row(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A row's children stand side by side, each at the width its shares give it."""
    gap = primitive.gap_px or 0
    out: list[Part] = []
    tallest = 0
    cursor = x_px
    for child, width in zip(
        primitive.children, _widths(style, primitive, ctx, w_px, cuts), strict=True
    ):
        parts, height = _place(style, [child], ctx, width, cuts, cursor, y_px, findings)
        out.extend(parts)
        tallest = max(tallest, height)
        cursor += width + gap
    return out, tallest


def _flow(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A flow's children stand side by side and wrap: a pairing line's title, kind, length."""
    gap = primitive.gap_px or 0
    row_gap = primitive.row_gap_px or 0
    lines: list[list[Part]] = [[]]
    for child in primitive.children:
        part = _natural(style, child, ctx, cuts)
        if part is None:
            continue
        if part.w_px > w_px and child.type == "text":
            # A child whose words are wider than the flow wraps at the flow's width: measured
            # at that width it breaks into lines, and it stands on a line of its own. A pairing
            # title 349 px wide in a 306 px column is the case (the manager's review, round 12).
            wrapped = leaf(style, child, ctx, w_px, cuts, 0, findings)
            if wrapped is None:
                continue
            if lines[-1]:
                lines.append([])
            lines[-1].append(replace(wrapped, w_px=w_px))
            lines.append([])
            continue
        filled = sum(one.w_px for one in lines[-1]) + gap * len(lines[-1])
        if lines[-1] and filled + gap + part.w_px > w_px:
            lines.append([part])
        else:
            lines[-1].append(part)
    out: list[Part] = []
    y = y_px
    for index, line in enumerate(lines):
        if index:
            y += row_gap
        cursor = x_px
        for part in line:
            # A flow child's box is the measure it stands in, not the natural width of its
            # words: a long span (a pairing's title) is 349 px of text in a 306 px column, and
            # the plan's box must not leave the paper (lane C's 275 px out).
            out.append(replace(part, x_px=cursor, y_px=y, w_px=min(part.w_px, w_px)))
            cursor += part.w_px + gap
        y += max((part.height_px for part in line), default=0)
    return out, y - y_px


def _widths(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
) -> list[int]:
    """Each child's width: its share, its own drawn width, or an equal part of the rest.

    A share of zero takes a part of what the fixed shares and the gaps leave, which is how a
    `1fr` column is written: `"shares": [20, 0]` is the note's number column and its words
    (page kit §5, the margin note). A child that is a picture states its width in the block -
    `flow.js`'s wide notice is `<w>px minmax(0, 1fr)` where `w` moves with the edition's
    scale - so a picture is drawn at its own slot's width and the words take what is left.
    """
    count = len(primitive.children)
    gap = primitive.gap_px or 0
    room = max(w_px - gap * (count - 1), 0)
    if primitive.shares is None:
        fixed = [
            picture_width(style, child, ctx, room) if child.type == "picture" else 0
            for child in primitive.children
        ]
        if not any(fixed):
            return [room // count] * count
        # A row is a pair: two things beside each other share it, so a picture never takes
        # more than its half of the room the gap leaves. Art that wants more than its words
        # stands above them instead (a stack, as `flow.js`'s card draws wide art).
        sharing = sum(1 for width in fixed if not width)
        cap = room // (sharing + 1)
        fixed = [min(width, cap) for width in fixed]
        rest = max(room - sum(fixed), 0) // max(sharing, 1)
        return [width or rest for width in fixed]
    fitted = [
        _natural_width(style, child, ctx, cuts, room) if share == "fit" else 0
        for child, share in zip(primitive.children, primitive.shares, strict=True)
    ]
    fixed = sum(share for share in primitive.shares if share != "fit" and share != 0)
    flexible = sum(1 for share in primitive.shares if share == 0)
    rest = max(room - fixed - sum(fitted), 0) // max(flexible, 1)
    widths: list[int] = []
    for child, share in zip(primitive.children, primitive.shares, strict=True):
        if share == "fit":
            widths.append(_natural_width(style, child, ctx, cuts, room))
        elif share == 0:
            widths.append(rest)
        else:
            widths.append(share)
    return widths


def _natural_width(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    cuts: Mapping[str, Cut],
    room_px: int,
) -> int:
    """A child's own width, for a row's `fit` share: a picture's slot, a marks row's marks.

    A text child is measured at its own words (the width its longest line takes), which is
    what a row's `fit` asks for. Nothing is wider than the room the row has.
    """
    if primitive.type == "picture":
        return min(picture_width(style, primitive, ctx, room_px), room_px)
    if primitive.type == "marks":
        _filled, of = marks(ctx)
        return min(marks_width(of), room_px)
    part = _natural(style, primitive, ctx, cuts) if primitive.type == "text" else None
    if part is None:
        return 0
    return min(part.w_px, room_px)


def _natural(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, cuts: Mapping[str, Cut]
) -> Part | None:
    """One flow child, measured on no line at all: its own width, from its own words."""
    if primitive.type not in ("text", "marks"):
        raise FlowError(f"a flow may hold text or marks, not a `{primitive.type}`")
    part = leaf(style, primitive, ctx, _NATURAL_PX, cuts, 0, [])
    if part is None:
        return None
    return replace(part, w_px=max((line.width_px for line in part.lines), default=0))


def _opened(parts: Sequence[Part]) -> list[Part]:
    """A block that opens its column: drop its top rule and the space above it (§7.3)."""
    if not parts:
        return []
    top = min(part.y_px for part in parts)
    first = next(part for part in parts if part.y_px == top)
    if first.type == "rule":
        drop = first.y_px + first.height_px
        rest = [part for part in parts if part is not first]
    else:
        drop = first.glue_px
        rest = list(parts)
    return [replace(part, y_px=part.y_px - drop) for part in rest]


def _glue(primitive: StylePrimitive) -> int:
    """The space the style puts above a part."""
    return primitive.glue.ideal_px if primitive.glue is not None else 0
