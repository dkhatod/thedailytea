"""A room's photograph (DK0554 M3, GAP-66): the one ground a photograph may take, and why not.

Split from `room.py`: the room draws blocks, this decides whether a picture may stand under
them. The gates, the duotone and the veil are the desk row's `PhotoSpec`; nothing here names a
desk. A refusal is a structured reason that names its gate.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import JsonScalar, Reason, contrast_ratio, mix
from app.curated.contracts.desk_records import PhotoSpec, RoomSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_draw import Filter, ShapeGeometry
from app.curated.contracts.page_plan import Palette, Primitive
from app.curated.contracts.style import Frame

from .picture_offer import PictureOffer, pictures_of_all


def _ink(palette: Palette, tone: str | None) -> str | None:
    """The hex a text tone prints in on this Look; none for a tone that is not text ink."""
    return {
        "chalk": palette.chalk,
        "soft": palette.muted_stock or palette.soft,
        "accent": palette.accent,
    }.get(tone or "")


def _need(photo: PhotoSpec, light: str, stock: str, ink: str, floor: float) -> float | None:
    """The thinnest scrim over the lightest the photograph can print that keeps `floor`."""
    scrim = photo.scrim_open
    while scrim <= photo.scrim_max + 1e-9:
        if contrast_ratio(ink, mix(light, stock, scrim)) >= floor:
            return scrim
        scrim += photo.scrim_step
    return None


def photo_ground(
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    palette: Palette | None,
    frame: Frame,
    placed: Sequence[Primitive] = (),
) -> tuple[list[Primitive] | None, Reason | None]:
    """The photograph that takes the whole sheet, when one passes every gate; else why not.

    Offers come from the one picture offer (`picture_offer`), the lead's first. A picture is
    refused by the first gate it fails and the reason names it: `no_picture`, `refused`,
    `too_small`, `low_subject`, `flat`, `contrast`. A photo is a duotone in the Look's own inks.
    The veil over it is not one sheet: it is thin where no text stands and as thick as each text
    box needs where one does, against the lightest pixel the duotone can print (large type keeps
    `floor_large`, small type `floor`), so the picture shows between the lines and the contrast
    is proved per box, not hoped.
    """
    photo = spec.photo
    if photo is None or spec.ground == "none":
        return None, None
    offers = pictures_of_all(items)

    def refused(why: str, **params: JsonScalar) -> tuple[None, Reason]:
        return None, Reason(
            kind="layout",
            code="room.ground",
            params={"ground": "word", "why": why, "parameter": "photo", **params},
        )

    if not offers:
        return refused("no_picture")
    if palette is None:
        return refused("no_palette")
    last = ""
    for offer in offers:
        last = _gate(offer, photo, frame)
        if last:
            continue
        light = mix(palette.stock, getattr(palette, photo.light_ink), photo.light_share)
        width, height = frame.width_px, frame.height_px
        count = photo.strips
        strip = height / count
        need = [photo.scrim_open] * count
        worst = 99.0
        failed = False
        for one in placed:
            ink = _ink(palette, one.tone) if one.type == "text" else None
            if ink is None:
                continue
            floor = photo.floor_large if (one.size_px or 0) >= photo.large_px else photo.floor
            thin = _need(photo, light, palette.stock, ink, floor)
            if thin is None:
                failed = True
                break
            first = max(0, int(one.y_px // strip))
            last_row = min(count - 1, int((one.y_px + one.h_px) // strip))
            for row in range(first, last_row + 1):
                need[row] = max(need[row], thin)
        if failed:
            last = "contrast"
            continue
        # Blend each strip toward its neighbours so the veil reads as a gradient, never a stripe.
        blend = [
            max(need[j] - photo.falloff * abs(i - j) for j in range(count)) for i in range(count)
        ]
        for one in placed:
            ink = _ink(palette, one.tone) if one.type == "text" else None
            if ink is None:
                continue
            row = min(count - 1, max(0, int((one.y_px + one.h_px / 2) // strip)))
            worst = min(worst, contrast_ratio(ink, mix(light, palette.stock, blend[row])))
        facts = offer.facts
        focus = facts.capacity.focus or (0.5, 0.4)
        picture = Primitive(
            type="picture", role="ground", x_px=0, y_px=0, w_px=width, h_px=height,
            src=offer.url, alt=offer.picture.label or "", credit=offer.picture.credit,
            picture_item_id=offer.item_id, picture_focal=focus,
            filter=Filter(kind="duotone", dark_hex=palette.stock, light_hex=light),
            group_id="room:photo",
        )  # fmt: skip
        # Strips share exact integer edges and equal neighbours merge: an overlap would paint
        # its row twice, and a seam would show where two veils meet.
        edges = [round(i * strip) for i in range(count)] + [height]
        runs: list[list[float]] = []
        for i in range(count):
            level = round(blend[i], 3)
            if runs and runs[-1][2] == level:
                runs[-1][1] = edges[i + 1]
            else:
                runs.append([edges[i], edges[i + 1], level])
        veils = [
            Primitive(
                type="shape", role="ground", x_px=0, y_px=int(top), w_px=width,
                h_px=int(bottom - top),
                shape=(
                    ShapeGeometry(
                        kind="path",
                        d=f"M0 0 H{width} V{int(bottom - top)} H0 Z",
                        fill_hex=palette.stock,
                    ),
                ),
                opacity=level, group_id="room:scrim",
            )
            for top, bottom, level in runs
        ]  # fmt: skip
        return [picture, *veils], Reason(
            kind="layout",
            code="room.ground",
            params={
                "ground": "photo", "item": offer.item_id, "source": offer.source,
                "px_w": facts.capacity.px_w or 0,
                "focus": "stated" if facts.capacity.focus else "centre",
                "scrim_open": photo.scrim_open, "scrim_max": round(max(blend), 2),
                "contrast": round(worst, 2), "parameter": "photo",
            },
        )  # fmt: skip
    return refused(last or "no_picture")


def _gate(offer: PictureOffer, photo: PhotoSpec, frame: Frame) -> str:
    """The first gate an offered picture fails, or an empty string when it passes them all."""
    facts = offer.facts
    if facts.affordance.refusal is not None:
        return "refused"
    stated = facts.capacity.contrast
    if stated is not None and stated < photo.min_contrast:
        return "flat"
    px_w = facts.capacity.px_w or 0
    if px_w < frame.width_px * photo.min_density:
        return "too_small"
    subject = facts.capacity.subject
    if (
        subject is not None
        and subject.confidence is not None
        and subject.confidence < photo.min_confidence
    ):
        return "low_subject"
    return ""
