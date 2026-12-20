"""The page-end band chooser: every viable form measured, the least air kept.

Split out of `flow/page_end_band.py` (which sat at its recorded budget) so choosing and
rendering stay two small modules; `page_end_band` imports `choose_band` back and `page_end`
reads it there.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.edition_shape import EditionShape
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .band_reason import form_reason
from .page_end_band import KICKER_AIR_PX, BandChoice, _fitted, _refusal
from .picture_moves import picture_treatment


def choose_band(
    style: Style,
    shape: EditionShape,
    frame_id: str,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    story: str,
    page: int,
    page_has_picture: bool,
    share: float,
    hole_px: int,
    width: int,
    type_scale: TypeScale | None,
    used: frozenset[str] | set[str],
) -> tuple[BandChoice | None, list[Reason]]:
    """Choose the form that leaves this page the least air, at the least taste.

    Every viable form is measured, not taken by a fixed order: a form that anchors to the foot
    fills the page to the foot, while a card after the coda leaves the air under it, so the
    measured page air decides first (owner, D224: no page gets worse). A form this edition
    already printed carries a small penalty, so variety holds where the page's air is equal;
    the family's preference breaks the last tie. A hard window or need still refuses a form
    outright, and the reason names it.
    """
    reasons: list[Reason] = []
    # **A figure makes a pick pop** (owner, 3 December 2026). The form is chosen by the air it
    # leaves, so a picture form loses to a rows form whenever the rows sit tighter. When the pool
    # holds a picture the style's own rows can cut, the picture form may spend the style's
    # `figure.band_bonus` of air: the band then prints a figure instead of a rule and a head, and
    # a band with no figure prints exactly as it did.
    figure = any(
        one in facts and picture_treatment(style, facts[one])[0] != "column" for one in ids
    )
    best: tuple[float, BandChoice] | None = None
    candidates = sorted(shape.band_forms, key=lambda one: -one.preference)
    for form in candidates:
        cause = _refusal(form, share, page_has_picture, frozenset())
        if cause is not None:
            reasons.append(form_reason(story, page, share, form.name, cause, shape))
            continue
        band, refusal = _fitted(
            style,
            shape,
            frame_id,
            cuts,
            facts,
            ids,
            form=form,
            story=story,
            width=width,
            type_scale=type_scale,
            hole_px=hole_px,
        )
        if band is None:
            reasons.append(form_reason(story, page, share, form.name, refusal, shape))
            continue
        # A foot anchor moves the remaining gap above the band; it does not remove it.
        air = max(0, hole_px - KICKER_AIR_PX - band.height_px) / max(1, hole_px)
        score = air + (0.03 if form.name in used else 0.0) - form.preference * 0.0001
        popping = figure and form.picture
        if popping:
            score -= style.figure.band_bonus
        if best is None or score < best[0]:
            cause_name = (
                "chosen_figure" if popping else "chosen_repeat" if form.name in used else "chosen"
            )
            best = (score, replace(band, cause=cause_name))
    if best is None:
        return None, reasons
    return best[1], reasons
