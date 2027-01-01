"""A block's measured parts, memoised per request by the frozen context it reads.

Split out of `flow/measure/block_layout.py` (at its recorded budget); `block_layout` imports
`render` back, so every caller that learned it there (row, pieces, leadhead, notices, ...) is
unchanged. Only the plain context is cached — the identity key names every BlockContext field.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from ..runtime import memo as memo_mod
from .block_parts import BlockContext, Part
from .measure.block_layout import TYPE_LEAD_PREFIX, _opened, render_primitives
from .measure.leadfit import LEAD_HEAD_BLOCKS, fit_lead_head
from .placement_errors import FlowError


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
            memo.renders.move_to_end(key)
            memo.hits["render"] += 1
            return list(hit[4])
    parts = _render_block(style, block_name, ctx, w_px, cuts)
    if memo is not None and key is not None:
        memo.misses["render"] += 1
        memo.remember_render(
            key,
            (style, cuts, ctx.item, ctx.type_scale, tuple(parts)),
            memo_mod.entry_bytes(parts),
        )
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
        or ctx.coverage is not None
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
