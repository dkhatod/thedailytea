"""The type cover's opening: the lead's own first paragraphs, never invented words.

A paragraph is a break the source already made (ADR a10 §3). The cover prints whole
paragraphs up to a reading step; a list-like body has no honest opening and keeps the
Statement cover instead.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..blocks import Part
from .page import render

#: At most two paragraphs at a first read, not a column's worth.
OPENING_MAX_CHARS = 760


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
    return render(
        style,
        "cover-opening-text",
        {"cover.opening": " ".join(chosen)},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
