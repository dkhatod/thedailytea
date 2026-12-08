"""The type cover's opening: the lead's own first paragraphs, never invented words.

A paragraph is a break the source already made (ADR a10 §3). The cover prints whole
paragraphs up to a reading step; a list-like body has no honest opening and keeps the
Statement cover instead.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part
from .page import render

#: At most two paragraphs at a first read, not a column's worth.
OPENING_MAX_CHARS = 760

#: The smallest printed width a cover picture is worth: below it the cover prints in type.
COVER_PICTURE_MIN_PX = 200


def compose(style: Style, lead: ItemFacts, cuts: Mapping[str, Cut], frame: Frame) -> list[Part]:
    """The opening band, or no band when the body offers no whole paragraph."""
    paragraphs = [
        block.text.strip()
        for block in lead.body
        if block.kind == "paragraph" and len(block.text.strip()) >= 80
    ]
    chosen: list[str] = []
    used = 0
    for paragraph in paragraphs:
        if used + len(paragraph) > OPENING_MAX_CHARS:
            break
        chosen.append(paragraph)
        used += len(paragraph)
        if len(chosen) == 2:
            break
    if not chosen:
        return []
    opening = render(
        style,
        "cover-opening-text",
        {"cover.opening": " ".join(chosen)},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return _lead_picture(style, lead, cuts, frame) + opening


def _lead_picture(
    style: Style, lead: ItemFacts, cuts: Mapping[str, Cut], frame: Frame
) -> list[Part]:
    """The lead's own picture over the opening, at the largest size its file holds.

    A type cover printed type only, so a day whose lead carried a picture printed a cover with no
    picture at all: the cast route skips the lead by design, and this route asked for none. The
    picture is offered here at the size it can honest print — the box is the material's, never the
    reverse — and a picture too small to read is left out rather than stretched.
    """
    if lead.picture is None or not (lead.picture.url or "").strip():
        return []
    measured = of(lead.picture)
    if not measured.affordance.usable_work_art:
        return []
    held = (measured.capacity.px_w or 0) / max(1.0, style.picture_density)
    if held < COVER_PICTURE_MIN_PX:
        return []
    width = int(min(frame.content_px, held))
    return render(
        style,
        "column-picture",
        {"item.title": lead.title},
        width,
        cuts,
        item=lead,
        type_scale=frame.type_scale,
    )
