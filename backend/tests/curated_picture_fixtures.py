"""Picture fixtures shared by tests: a drawn stand-in with independently stated scene facts."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.curated.contracts.blocks import CreditLabel, Picture, PictureKind
from app.curated.contracts.common import HexColour
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    PicturePalette,
    PictureRefusal,
    facts_for,
)


def stated_picture(
    *,
    url: str | None = None,
    kind: PictureKind | None = None,
    label: str | None = None,
    credit: str | None = None,
    caption: str | None = None,
    credit_label: CreditLabel | None = None,
    capacity: PictureCapacity | None = None,
    palette: PicturePalette | None = None,
    colour: HexColour | None = None,
    missing: bool = False,
    refusal: PictureRefusal | None = None,
) -> Picture:
    """A picture stating its facts the canonical way, through the one facts_for ingest uses."""
    return Picture(
        kind=kind,
        url=url,
        label=label,
        credit=credit,
        caption=caption,
        credit_label=credit_label,
        facts=facts_for(
            url=url,
            capacity=capacity,
            palette=palette,
            colour=colour,
            missing=missing,
            refusal=refusal,
        ),
    )


def unsized(picture: Picture) -> Picture:
    """The picture restated with no stated shape or pixels, its facts recomputed once."""
    capacity = picture.facts.capacity.model_copy(
        update={"aspect_label": None, "px_w": None, "px_h": None}
    )
    return recast(picture, capacity=capacity)


_UNSET: Any = object()


def recast(
    picture: Picture,
    *,
    url: Any = _UNSET,
    capacity: PictureCapacity | None = None,
    missing: bool = False,
    kind: Any = _UNSET,
    label: Any = _UNSET,
    credit: Any = _UNSET,
    caption: Any = _UNSET,
    credit_label: Any = _UNSET,
) -> Picture:
    """The picture restated at a new address, capacity or identity, its facts from facts_for."""
    address = picture.url if url is _UNSET else url
    prior = picture.facts.affordance.refusal
    refusal = prior if prior in ("author_image", "source_chrome") else None
    return Picture(
        kind=picture.kind if kind is _UNSET else kind,
        url=address,
        label=picture.label if label is _UNSET else label,
        credit=picture.credit if credit is _UNSET else credit,
        caption=picture.caption if caption is _UNSET else caption,
        credit_label=picture.credit_label if credit_label is _UNSET else credit_label,
        facts=facts_for(
            url=address,
            capacity=capacity if capacity is not None else picture.facts.capacity,
            palette=picture.facts.palette,
            colour=picture.facts.colour,
            missing=missing,
            refusal=refusal,
            renditions=picture.facts.renditions,
            absent=picture.facts.absent,
            content_hash=picture.facts.content_hash,
            enlargement=picture.facts.enlargement,
        ),
    )


def drawn_picture(
    *,
    unsized: bool = False,
    aspect: str | None = "3:2",
    size: tuple[int, int] | None = None,
    quiet_region: Any = None,
    lettering: Sequence[Sequence[float]] | None = None,
    palette: Any = None,
    subject: Any = None,
    content_hash: str | None = None,
    measured: bool = True,
    **values: Any,
) -> Picture:
    """A stand-in picture the layout will print, measured as a fetched file would be.

    Each scene fact is stated only when the caller states it: a quiet region, lettering boxes,
    a palette, a subject box, a content digest, or the measurement status. Unstated capabilities
    stay absent, and `measured=False` states an unmeasured negative rather than inventing facts.
    """
    wide, tall = (int(part) for part in (aspect or "3:2").split(":"))
    short = 1000
    capacity: dict[str, Any] = {"aspect_label": aspect}
    if size is not None:
        capacity["px_w"] = size[0]
        capacity["px_h"] = size[1]
    elif not unsized:
        capacity["px_w"] = short if wide >= tall else short * wide // tall
        capacity["px_h"] = short * tall // wide if wide >= tall else short
    if quiet_region is not None:
        capacity["quiet_region"] = quiet_region
    if lettering is not None:
        capacity["baked_text"] = list(lettering)
    if subject is not None:
        capacity["subject"] = subject
    facts: dict[str, Any] = {
        "capacity": capacity,
        "affordance": {
            "usable_work_art": measured,
            "refusal": None,
            "measured": measured,
        },
    }
    if palette is not None:
        facts["palette"] = palette
    if content_hash is not None:
        facts["content_hash"] = content_hash
    return Picture.model_validate({**values, "facts": facts})
