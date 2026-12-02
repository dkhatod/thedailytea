"""Is the type readable where it stands: one row's ink measured against the art under it.

The type got this rule after the numeral did; before it, cream stood on cream sky. A type row
that an art row stands under is measured against that art's sampled tones, with the layer's
scrim and with it dropped, and the pair that reaches furthest wins. The scrim the page then
draws is written on the picture, so the reason and the pixels agree.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Box, Reason, contrast_ratio
from app.curated.contracts.facts import Picture
from app.curated.contracts.page_plan import Palette, Primitive
from app.curated.contracts.type_ground import (
    BODY_FLOOR,
    DISPLAY_FLOOR,
    DISPLAY_PX,
    samples_under,
    worst,
)


@dataclass(frozen=True)
class Backdrop:
    """The art a type row stands on: its drawn box, its measured tones, and its scrim."""

    box: tuple[int, int, int, int]
    picture: Picture
    scrim_px: int
    scrim_side: str
    scrim_core_px: int
    focal: tuple[float, float] | None
    night: str | None


def backdrop_under(backdrops: Sequence[Backdrop], part: Primitive) -> Backdrop | None:
    """The last art drawn under a type part's own run (an overlay stands on the art below)."""
    cx = part.x_px + max(1, part.w_px) / 2
    cy = part.y_px + max(1, part.h_px) / 2
    for back in reversed(backdrops):
        x, y, w, h = back.box
        if x <= cx <= x + w and y <= cy <= y + h:
            return back
    return None


def run_box(part: Primitive) -> tuple[int, int, int, int]:
    """The box the glyphs themselves cover, from the measured lines, not the stated width."""
    width = max((line.width_px for line in part.lines), default=part.w_px)
    return part.x_px, part.y_px, max(1, int(width)), max(1, part.h_px)


def readable(
    part: Primitive,
    back: Backdrop,
    palette: Palette,
) -> tuple[Primitive, Reason | None]:
    """One type row's tone, measured against the art under its own run.

    The numeral got this rule at L2.2; the type did not, so cream stood on cream sky. The
    stated tone is kept when it clears the WCAG floor under every sampled cell. Otherwise
    the two inks and the chalk are tried, with the layer's scrim and with it dropped, and
    the pair that reaches furthest wins. The scrim the page then draws is written on the
    picture, so the reason and the pixels agree. When no ink clears, the best one prints
    and the page states the ratio it could not reach.
    """
    if part.role == "numeral":
        # The numeral owns its own fill decision (L2.2): its tone is the fallback the
        # `numeral.clip` effect already measured, and a later rule must not overwrite it.
        return part, None
    floor = DISPLAY_FLOOR if (part.size_px or 0) >= DISPLAY_PX else BODY_FLOOR
    # The reader resolves a tone against the page's ground, not the art's: on the watch
    # stock every ink tone prints light (`textColourOn`). The measured rule must draw the
    # colour it chose, so it writes the existing `fill_ink` slot the reader already reads.
    dark_page = contrast_ratio(palette.stock, "#ffffff") >= 4.5
    light = palette.chalk if dark_page else palette.paper
    dark = palette.stock if dark_page else palette.ink
    stated = {
        "paper": palette.paper,
        "chalk": palette.chalk,
        "stock": palette.stock,
        "ink": light if dark_page else dark,
        # An accent label is measured too: a kicker on a bright band read 1.01:1 before.
        "accent": palette.accent,
    }.get(part.tone)
    with_scrim = samples_under(
        back.picture,
        Box(*back.box),
        run_box(part),
        scrim_px=back.scrim_px,
        core_px=back.scrim_core_px,
        side=back.scrim_side,
        night=back.night or "#121f27",
        focal=back.focal,
    )
    if not with_scrim or stated is None:
        return part, None
    if worst(stated, with_scrim) >= floor:
        return part, None
    ratio, colour = max(((worst(light, with_scrim), light), (worst(dark, with_scrim), dark)))
    form = part.form
    if form is None:
        return part, None
    drawn = part.model_copy(update={"form": form.model_copy(update={"fill_ink": colour})})
    return drawn, Reason(
        kind="art",
        code="type.contrast_low" if ratio < floor else "type.contrast_fitted",
        params={
            "role": str(part.role),
            "stated": str(part.tone),
            "ink": colour,
            "ratio": round(ratio, 2),
            "floor": floor,
            "scrim_px": back.scrim_px,
        },
    )
