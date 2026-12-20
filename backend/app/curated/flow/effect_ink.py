"""The numeral fill's fallback ink: the show's own measured colour, else the page's paper.

Moved from `composition_effects` when page parts needed `compile_effects` without a form
direction; its inputs and answer are unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import InkSource, chord_for, contrast_ratio
from app.curated.contracts.facts import Picture
from app.curated.contracts.page_plan import Palette
from app.curated.contracts.picture_facts import of


def fallback_ink(
    scored: Sequence[tuple[float, Picture | None, str]],
    *,
    ink_order: tuple[InkSource, ...],
    page: Palette | None,
    plane: str | None,
    floor: float,
) -> tuple[str | None, str]:
    """The show's own colour that clears the plane, else the page's paper.

    `scored` is the show's printable art in measured-contrast order, so the first
    colour is the art the numeral would have been cut from. `accent` and `ink` are the
    palette values ingest already measured; `paper` is the page's own colour, from the
    same palette the plane came from. Nothing is invented: a colour no source measured
    is never printed, and the caller then keeps the stated tone.
    """
    for _ratio, picture, source in scored:
        palette = of(picture).palette if picture is not None else None
        if palette is None or plane is None:
            continue
        for name in ink_order:
            colour = {
                "accent": (
                    palette.accent if contrast_ratio(palette.accent, plane) >= floor else None
                ),
                "light": chord_for(palette.accent, contrast_floor=floor).accent,
                "ink": palette.ink,
            }.get(name)
            if colour is not None and contrast_ratio(colour, plane) >= floor:
                return colour, f"{source.partition('.')[2]}.{name}"
    if (
        "paper" in ink_order
        and page is not None
        and plane is not None
        and contrast_ratio(page.paper, plane) >= floor
    ):
        return page.paper, "paper"
    return None, "none"
