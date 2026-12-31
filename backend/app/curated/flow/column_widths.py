"""A row's measure, divided among its children: shares, fits, and a picture's own slot.

`_row` lays children side by side and `_flow` packs them into lines; both ask this module how
wide each child may be. A share of zero takes a part of what the fixed shares and the gaps
leave, a `fit` child states its own width, and a picture is drawn at its slot's width.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from .block_parts import BlockContext, Part, copy_part, leaf, marks
from .marks_width import marks_width
from .picture_width import picture_width
from .placement_errors import FlowError

#: A width no line reaches, so a flow child is measured at the width of its own words.
NATURAL_PX = 10_000


def widths_of(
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
    shares = primitive.shares_for(ctx.frame_id)
    if shares is None:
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
        natural_width(style, child, ctx, cuts, room) if share == "fit" else 0
        for child, share in zip(primitive.children, shares, strict=True)
    ]
    fixed = sum(share for share in shares if share != "fit" and share != 0)
    flexible = sum(1 for share in shares if share == 0)
    rest = max(room - fixed - sum(fitted), 0) // max(flexible, 1)
    widths: list[int] = []
    for child, share in zip(primitive.children, shares, strict=True):
        if share == "fit":
            widths.append(natural_width(style, child, ctx, cuts, room))
        elif share == 0:
            widths.append(rest)
        else:
            widths.append(share)
    return _with_floor(style, primitive, widths, shares, ctx, cuts)


#: The children of a row that read as a column of text: their measure is a reader's measure.
READING_TYPES = ("text",)


def _with_floor(
    style: Style,
    primitive: StylePrimitive,
    widths: list[int],
    shares: Sequence[object],
    ctx: BlockContext,
    cuts: Mapping[str, Cut],
) -> list[int]:
    """A row's fitted child may not starve its words: every text child keeps a floor.

    A row states shares — `["fit", 0]` is a label and its sentence — and a long label takes its
    own width first, leaving the sentence whatever remains. On the art paper's colophon that
    remainder was 132 px, three lines of a sentence read as a column of its own (3 Dec 2026).
    So the fitted child gives back what the floor needs, and the floor is the style's row
    (`flow.min_text_px`) rather than a number in this module.
    """
    floor = int(style.labels.get("flow.min_text_px", "0") or 0)
    if not floor or len(widths) < 2:
        return widths
    # Only a **flowing** child (`share == 0`) may be starved by a fit: a fixed column states its
    # own width on purpose — the note's 20 px number column is a numeral, not a column of words.
    starved = [
        index
        for index, (child, share, width) in enumerate(
            zip(primitive.children, shares, widths, strict=True)
        )
        if share == 0
        and child.type in READING_TYPES
        and 0 < width < floor
        and natural_width(style, child, ctx, cuts, NATURAL_PX) > width
    ]
    for index in starved:
        need = floor - widths[index]
        # The room comes from the widest child that can spare it: a fitted label, a picture, or
        # a fixed column with air above the floor. Nothing drops under its own floor to pay.
        donors = sorted(
            (
                (other, width)
                for other, width in enumerate(widths)
                if other != index
                and width - floor > 0
                and not (primitive.children[other].type in READING_TYPES and widths[other] <= floor)
            ),
            key=lambda row: -row[1],
        )
        for other, width in donors:
            give = min(need, width - floor)
            if give <= 0:
                continue
            widths[other] -= give
            widths[index] += give
            need -= give
            if need <= 0:
                break
    return widths


def natural_width(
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
    part = natural_part(style, primitive, ctx, cuts) if primitive.type == "text" else None
    if part is None:
        return 0
    return min(part.w_px, room_px)


def natural_part(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, cuts: Mapping[str, Cut]
) -> Part | None:
    """One flow child, measured on no line at all: its own width, from its own words."""
    if primitive.type not in ("text", "marks"):
        raise FlowError(f"a flow may hold text or marks, not a `{primitive.type}`")
    part = leaf(style, primitive, ctx, NATURAL_PX, cuts, 0, [])
    if part is None:
        return None
    return copy_part(part, w_px=max((line.width_px for line in part.lines), default=0))
