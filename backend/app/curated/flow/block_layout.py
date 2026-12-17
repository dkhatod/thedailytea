"""Compose block primitives into measured layouts."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from .blocks import BlockContext, Part
from . import memo as memo_mod
from .branch_layout import _place
from .errors import FlowError
from .leadfit import LEAD_HEAD_BLOCKS, fit_lead_head

#: A cover that sets its lead in type prints the lead's own words as its standfirst, so a deck line
#: the resolver refused is an empty row: it must not leave its glue under the headline, where the
#: credit hangs off the headline's foot (the 14 December review: 48 px, more than a line). The
#: pictured front's `cover-lead` states no deck line at all, and it is not named here.
TYPE_LEAD_PREFIX = "cover-lead-type"


@dataclass(frozen=True)
class RenderResult:
    """What one block measured: its parts, the rows it could not place, and its reasons.

    A block never paginates and never drops what it cannot fit: it reports, and the page
    (or the recipe) decides. `unplaced` counts the list rows a repeat could not stand on
    this box, and `findings` states every limit it met as a structured reason.
    """

    parts: list[Part] = field(default_factory=list)
    unplaced: int = 0
    findings: tuple[Reason, ...] = ()


def render_primitives(
    style: Style,
    primitives: Sequence[StylePrimitive],
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    box: tuple[int, int, int, int] | None = None,
    findings: list[Reason] | None = None,
) -> RenderResult:
    """Measure a run of primitives, optionally inside a stated box (a page shape's row).

    `box` is `(x, y, w, h)`: the row a shape solved. The width is the measure; the height
    is what a native row may take, so a picture or a rule that fills it knows its room.
    No box is the block's own measure at the page origin, which is every caller before L2.
    `findings` (when the caller collects them) takes every reason the parts stated, so a
    page shape records an absent fact or a cut word; without it the reasons stay local.
    """
    x_px, y_px, room_px = (box[0], box[1], box[2]) if box is not None else (0, 0, w_px)
    if box is not None and box[3]:
        ctx = replace(ctx, box_h_px=box[3])
    stated: list[Reason] = []
    parts, _height = _place(style, primitives, ctx, room_px, cuts, x_px, y_px, stated)
    if findings is not None:
        findings.extend(stated)
    if stated and not any(part.finding is not None for part in parts):
        # The part that could not fill its slot printed nothing (its words were all slots), so
        # the reason rides the block's first part: the page still says what it could not print.
        parts = [replace(parts[0], finding=stated[0]), *parts[1:]] if parts else parts
    return RenderResult(parts=parts, findings=tuple(stated))


@fit_lead_head
def _render_block(
    style: Style,
    block_name: str,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    box: tuple[int, int, int, int] | None = None,
) -> list[Part]:
    if block_name in LEAD_HEAD_BLOCKS or block_name.startswith(TYPE_LEAD_PREFIX):
        ctx = replace(ctx, omit_empty_deck_gap=True)
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no block `{block_name}`")
    result = render_primitives(style, block.primitives, ctx, w_px, cuts, box=box)
    return _opened(result.parts) if ctx.open else result.parts


def render(
    style: Style,
    block_name: str,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    box: tuple[int, int, int, int] | None = None,
) -> list[Part]:
    """The block's parts in reading order, each measured at `w_px` (or its column of a row).

    A block's measure is a pure function of the frozen style, cuts, item and context, so the
    request's memo keeps it: the page-end band asks the same cell at the same width for every
    form and row count, and the settle recomposes the same stories many times. Only the plain
    block context (no rows, picture, or scope objects whose identity would need pinning) is
    cached; the rest always measures.
    """
    memo = memo_mod.active()
    key = _render_key(style, block_name, ctx, w_px, cuts, box) if memo is not None else None
    if memo is not None and key is not None:
        hit = memo.renders.get(key)
        if (
            hit is not None
            and hit[0] is style
            and hit[1] is cuts
            and hit[2] is ctx.item
            and hit[3] is ctx.type_scale
        ):
            memo.hits["render"] += 1
            return list(hit[4])
    parts = _render_block(style, block_name, ctx, w_px, cuts, box=box)
    if memo is not None and key is not None:
        memo.misses["render"] += 1
        memo.renders[key] = (style, cuts, ctx.item, ctx.type_scale, tuple(parts))
        memo._bounded(memo.renders)
    return parts


def _render_key(
    style: Style,
    block_name: str,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    box: tuple[int, int, int, int] | None,
) -> tuple[object, ...] | None:
    """A cheap exact key for the plain block context, or None when an object needs pinning."""
    if (
        ctx.rows
        or ctx.picture is not None
        or ctx.focal is not None
        or ctx.entry_scope is not None
        or ctx.cell_scope is not None
        or ctx.board_preset is not None
        or not isinstance(ctx.values, Mapping)
        or box is not None
    ):
        return None
    values = tuple(ctx.values.items())
    try:
        hash(values)
    except TypeError:
        return None
    return (
        id(style),
        id(cuts),
        block_name,
        w_px,
        values,
        id(ctx.item),
        id(ctx.type_scale),
        ctx.open,
        ctx.picture_stated,
        ctx.scale,
        ctx.omit_empty_deck_gap,
        ctx.box_h_px,
        ctx.frame_id,
        ctx.entry_count,
        ctx.entry_index,
        ctx.hold_w_px,
        ctx.hold_h_px,
        ctx.picture_span_px,
    )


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
