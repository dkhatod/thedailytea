"""Which move a body picture gets, and the scale that states it (ADR-0113 §3).

A treatment is a way of printing a picture — a column beside the type, a bleed to the trim,
a loupe on a detail. The style states rows (`styles/magazine/pictures.json`), the chooser
picks the first row that holds, and this module carries the pick onto the picture part the
page writes, so the plan states the move and the reason it earned.

Edition 1 draws one move (owner's D80 scope). The style still states every row, so a later
edition widens `EDITION_ONE_TREATMENTS` with its renderer rather than writing its rows; the
gate keeps this build from stating a move it cannot draw.
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_scale import PictureScale
from app.curated.contracts.picture_treatment import choose_treatment
from app.curated.contracts.style import Style

from .columns import Item

#: The treatments Edition 1 draws (owner's D80 scope). The rest stay vocabulary: the style
#: may state rows for them, and `picture_treatment` never picks one a page cannot draw.
EDITION_ONE_TREATMENTS: frozenset[str] = frozenset({"column", "on_paper"})


def picture_treatment(style: Style, item: ItemFacts) -> tuple[str, Reason | None]:
    """The treatment this build draws for one picture, and the row's reason.

    `EDITION_ONE_TREATMENTS` is the gate, not the style: the style states eight moves so a
    later edition has its rows already written, and this build refuses to state one it
    cannot draw.
    """
    rows = [row for row in style.picture_treatments if row.treatment in EDITION_ONE_TREATMENTS]
    if not rows:
        return "column", None
    return choose_treatment(rows, item)


def apply_treatment(item: Item, style: Style, facts: ItemFacts, picture: Picture) -> Item:
    """The same item with its picture part stating the chosen treatment and its reason.

    A picture the body block already sets (a `caption:` card) is about the picture's own
    facts, not the article's lead, so the facts are copied with this block's picture rather
    than read from the item.
    """
    treatment, reason = picture_treatment(style, facts.model_copy(update={"picture": picture}))
    row = next((r for r in style.picture_treatments if r.treatment == treatment), None)
    clip = row.clip if row is not None else None
    parts = tuple(
        replace(part, picture_scale=_treated_scale(part.picture_scale, treatment, reason, clip))
        if part.picture_scale is not None
        else part
        for part in item.parts
    )
    return replace(item, parts=parts)


def _treated_scale(
    scale: PictureScale, treatment: str, reason: Reason | None, clip: str | None
) -> PictureScale:
    """The scale with the row's treatment, its ink and its reason; a copy, never in place."""
    reasons = (*scale.reasons, reason) if reason is not None else scale.reasons
    return scale.model_copy(update={"treatment": treatment, "reasons": reasons, "clip": clip})


__all__ = ["EDITION_ONE_TREATMENTS", "apply_treatment", "picture_treatment"]
