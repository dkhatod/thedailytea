"""A block's measured parts, memoised per request by the frozen context it reads.

Split out of `flow/block_layout.py` (which sat at its recorded budget); `block_layout` imports
`render` back, so every caller that learned it there (row, pieces, leadhead, notices, ...) is
unchanged. Only the plain context is cached — the identity key names every BlockContext field.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from . import memo as memo_mod
from .block_layout import TYPE_LEAD_PREFIX, _opened, render_primitives
from .blocks import SLOT, BlockContext, Part
from .errors import FlowError
from .leadfit import LEAD_HEAD_BLOCKS, fit_lead_head
from .part_ops import with_part as replace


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
        if hit is not None and hit[0] is style and hit[1] is cuts:
            memo.renders.move_to_end(key)
            memo.hits["render"] += 1
            return list(hit[4])
    parts = _render_block(style, block_name, ctx, w_px, cuts)
    if memo is not None and key is not None:
        memo.misses["render"] += 1
        memo.renders[key] = (style, cuts, ctx.item, ctx.type_scale, tuple(parts))
        memo._bounded(memo.renders)
    return parts


def _slot_names(style: Style, block_name: str) -> frozenset[str] | None:
    """Every slot name a block's own tree can read: text templates and `requires` paths."""
    block = style.blocks.get(block_name)
    if block is None:
        return None
    names: set[str] = set()

    def walk(primitives: object) -> None:
        for primitive in primitives:  # type: ignore[attr-defined]
            text = getattr(primitive, "text", None) or ""
            names.update(match[1:-1] for match in SLOT.findall(text))
            for predicate in getattr(primitive, "requires", ()):
                names.add(predicate.path)
            children = getattr(primitive, "children", None)
            if children:
                walk(children)

    walk(block.primitives)
    # Code paths read these two outside a template: a repeat cell's weight, a vertical run's
    # absent-fact reason. A slot the block never names is not in its key.
    names.update(("entry.weight", "entry.series_id"))
    return frozenset(names)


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
    memo = memo_mod.active()
    sid = id(style)
    cached = memo.slots.get((sid, block_name)) if memo is not None else None
    if cached is not None and cached[0] is style:
        used = cached[1]
    else:
        used = _slot_names(style, block_name)
        if memo is not None and used is not None:
            memo.slots[(sid, block_name)] = (style, used)
    if used is None:
        return None
    values = tuple((name, value) for name, value in ctx.values.items() if name in used) + tuple(
        (name, _ABSENT) for name in sorted(used) if name not in ctx.values
    )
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
        memo_mod.item_key(memo, ctx.item)
        if memo is not None
        else memo_mod.item_key(None, ctx.item),
        memo_mod.scale_key(memo, ctx.type_scale)
        if memo is not None
        else _scale_text(ctx.type_scale),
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


#: A slot the block names but the caller did not pass: render emits an unfilled-slot finding.
_ABSENT = object()


def _scale_text(type_scale: object) -> str:
    if not getattr(type_scale, "roles", None) and (
        getattr(type_scale, "text", 1.0) == 1.0 and getattr(type_scale, "display", 1.0) == 1.0
    ):
        return "default"
    return type_scale.model_dump_json()  # type: ignore[attr-defined]
