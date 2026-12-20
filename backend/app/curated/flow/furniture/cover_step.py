"""The type front's display step: the largest rung of the block's own ladder the page can hold.

A cover's headline is a size the style states, not one the composer writes: `tokens.json` gives a
display role a fit ladder (`TypeSpec.sizes`) and a line cap, `flow/measure/block_text.py` keeps the
largest rung whose words fit the cap at the block's measure. That answers "how big may this title
be in this column"; it cannot answer "how big may it be on this page", because the page also owes
the reader the lead's own words and one band of air.

This module answers the second question, and only it: try the rungs largest first, and keep the
first whose page still stands with the opening the lead earned. Split from `cover.py` at the size
ceiling, with the one responsibility that splitting exposed.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from app.curated.contracts.style import Style

from ..block_parts import Part
from ..measure.block_layout import height_of
from .cover_air import band_px, gaps_below_head, glue_px


def reserved(stacked: list[Part], head: list[Part], style: Style) -> int:
    """The height a stack needs with its own air paid for: the band and one step per gap."""
    return height_of(stacked) + glue_px(style) * gaps_below_head(stacked, head) + band_px(style)


def largest_rung(
    style: Style,
    block: str,
    draw: Callable[[str, Style], list[Part]],
    opening: list[Part],
    holds: Callable[[list[Part], list[Part]], bool],
) -> list[Part]:
    """The largest display step whose page still holds `opening`; else the block's own step.

    `draw(block, sheet)` prints the lead block from a sheet; `holds(body, opening)` says whether the
    page it would make fits. The rungs are the style's, descending as `tokens.json` states them; a
    frame that holds none keeps the smallest and lets the cut loop state that the opening gave way.
    """
    role = title_role(style, block)
    spec = style.types.get(role)
    if spec is None or not spec.sizes:
        return draw(block, style)
    for rung in sorted(spec.sizes, reverse=True):
        trial = draw(block, at(style, role, rung))
        # The token's line cap is the other half of its ladder: a rung whose words need more
        # lines than the role allows is not a step this front may take, however well it fits.
        printed = max((len(part.lines) for part in trial if part.role == "title"), default=0)
        if spec.lines is not None and printed > spec.lines:
            continue
        if holds(trial, opening):
            return trial
    return draw(block, style)


def title_role(style: Style, block: str) -> str:
    """The block's display line: the text style it prints at its own largest step."""
    drawn = style.blocks.get(block)
    sizes: dict[str, float] = {}
    for one in _text_styles(drawn.primitives if drawn is not None else ()):
        spec = style.types.get(one.style)
        if spec is not None:
            sizes[one.style] = float(spec.size_px)
    return max(sizes, key=lambda name: sizes[name]) if sizes else ""


def at(style: Style, role: str, size: float) -> Style:
    """The sheet with one display role set at `size`: a ladder rung, chosen by the page.

    The role's own leading is kept at its stated offset from the size, and its ladder is cleared so
    the typesetter does not step it again: the page has already decided.
    """
    spec = style.types[role]
    scaled = spec.model_copy(
        update={
            "size_px": size,
            "line_px": size + (spec.line_px - spec.size_px),
            "sizes": None,
        }
    )
    return style.model_copy(update={"types": {**style.types, role: scaled}})


def _text_styles(primitives: Sequence[Any]) -> list[Any]:
    """Every text primitive in a block tree."""
    out: list[Any] = []
    for one in primitives:
        if getattr(one, "type", "") == "text":
            out.append(one)
        out.extend(_text_styles(getattr(one, "children", ()) or ()))
    return out
