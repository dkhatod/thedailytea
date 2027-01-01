"""Resolve a style row's tone treatment into the plan's stated filter inks."""

from __future__ import annotations

from ..contracts.block_language import Primitive as StylePrimitive
from ..contracts.page_draw import Filter
from ..contracts.page_plan import Palette


def filter_of(row: StylePrimitive, palette: Palette | None) -> Filter | None:
    """The row's treatment, with its palette slots resolved to the page's own colours."""
    treatment = row.filter
    if treatment is None:
        return None

    def colour(name: str | None) -> str | None:
        if name is None or palette is None:
            return None
        return getattr(palette, name, None)

    return Filter(
        kind=treatment.kind,
        dark_hex=colour(treatment.dark),
        light_hex=colour(treatment.light),
        ink_hex=colour(treatment.ink),
        pitch_px=treatment.pitch_px,
        angle_deg=treatment.angle_deg,
        alpha=treatment.alpha,
    )


__all__ = ["filter_of"]
