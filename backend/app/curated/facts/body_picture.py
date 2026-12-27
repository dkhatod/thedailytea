"""One body image block as the Picture record the facts and pages read.

Split from `facts/body.py` when that module was at its recorded budget: the block-to-picture
mapping is one responsibility, and this keeps the source-stated picture kind (`picture_kind`)
and the measurement fields in one place. A body picture is sized only where its URL or payload
states a size, and its measurements travel with the block (`picture_facts`).
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.facts import Picture

from .pictures import sized


def body_picture(entry: dict[str, Any]) -> Picture | None:
    """A body picture, sized only where its URL states a size, its caption made printable."""
    return sized(
        url=entry.get("url"),
        credit=entry.get("credit"),
        kind=entry.get("picture_kind"),
        width=entry.get("width"),
        height=entry.get("height"),
        sharpness=entry.get("sharpness"),
        contrast=entry.get("contrast"),
        focus_x=entry.get("focus_x"),
        focus_y=entry.get("focus_y"),
        ink=entry.get("ink"),
        flat=entry.get("flat"),
        edge=entry.get("edge"),
        missing=entry.get("missing"),
        unmeasured_reason=entry.get("unmeasured_reason"),
        px_source=entry.get("px_source"),
        frame=entry.get("frame"),
        bars=entry.get("bars"),
        caption=entry.get("caption"),
        caption_top=entry.get("caption_top"),
        subject=entry.get("subject"),
        baked_text=entry.get("baked_text"),
        picture_facts=entry.get("picture_facts"),
    )
