"""Compose block primitives into measured layouts."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from .blocks import BlockContext, Part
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
def render(
    style: Style,
    block_name: str,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    box: tuple[int, int, int, int] | None = None,
) -> list[Part]:
    """The block's parts in reading order, each measured at `w_px` (or its column of a row)."""
    if block_name in LEAD_HEAD_BLOCKS or block_name.startswith(TYPE_LEAD_PREFIX):
        ctx = replace(ctx, omit_empty_deck_gap=True)
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no block `{block_name}`")
    result = render_primitives(style, block.primitives, ctx, w_px, cuts, box=box)
    return _opened(result.parts) if ctx.open else result.parts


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
