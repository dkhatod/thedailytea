"""A bounded type fit for a lead head that would push its first body line into the folio.

A page's head must leave room for one body line above the content foot. The plain lead
head is the one block whose caller omits the frame's type scale, so a phone can set an A4
title over seven lines. This decorator re-renders that head at successively smaller
factors, stops at the first that fits, and keeps every word. The frame's own factors are
the smallest step: this closes a missing handoff, not a new setting.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from functools import wraps
from typing import TYPE_CHECKING, Protocol

from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

if TYPE_CHECKING:
    from .blocks import BlockContext, Part

#: Lead heads are the only blocks whose caller may omit the frame's type scale.
LEAD_HEAD_BLOCKS = frozenset({"lead-head", "lead-head-square", "lead-head-tall"})

#: One step at a time, and never below the frame's own display factor.
FIT_STEPS = (1.0, 0.95, 0.90, 0.85, 0.80, 0.75)


class _Render(Protocol):
    """The renderer this wraps: a block, measured at a width, with its type scale."""

    def __call__(
        self, style: Style, block_name: str, ctx: BlockContext, w_px: int, cuts: Mapping[str, Cut]
    ) -> list[Part]: ...


def fit_lead_head(render: _Render) -> _Render:
    """Give a lead head less type only when its original measure leaves no body line.

    The measure is the rendered head's own parts, not a plan or a guess: the first step that
    ends above the body's one-line reserve wins. A caller that states its type scale is left
    alone, so the story exhibit's already-scaled head is never shrunk twice.
    """

    @wraps(render)
    def fitted(
        style: Style, block_name: str, ctx: BlockContext, w_px: int, cuts: Mapping[str, Cut]
    ) -> list[Part]:
        if block_name not in LEAD_HEAD_BLOCKS or ctx.type_scale != TypeScale():
            return render(style, block_name, ctx, w_px, cuts)
        frame = next(
            (
                one
                for one in style.frames
                if one.content_px == w_px and one.type_scale != TypeScale()
            ),
            None,
        )
        if frame is None:
            return render(style, block_name, ctx, w_px, cuts)
        budget = frame.height_px - frame.margin_top_px - frame.margin_bottom_px - 2 * frame.line_px
        parts = render(style, block_name, ctx, w_px, cuts)
        if _height(parts) <= budget:
            return parts
        for step in FIT_STEPS[1:]:
            trial = replace(
                ctx,
                type_scale=TypeScale(
                    text=round(ctx.type_scale.text * step, 2),
                    display=round(ctx.type_scale.display * step, 2),
                ),
            )
            parts = render(style, block_name, trial, w_px, cuts)
            if _height(parts) <= budget:
                return parts
        return parts

    return fitted


def _height(parts: Sequence[Part]) -> int:
    """The deepest bottom a block's parts reach."""
    return max((part.y_px + part.height_px for part in parts), default=0)
