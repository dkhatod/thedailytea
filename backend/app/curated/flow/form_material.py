"""Rules a routed form reads from its material: palette, ground and arrangement.

This module owns no form id and no pixel. It answers three questions from typed facts —
what chord an entry's own art gives, which of its pictures can be the sky, and which
arrangement the day affords — and states each answer as a structured reason. The style
states the floors and the house Look; the material decides the rest (method §0, §10).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.blocks import PicturePalette
from app.curated.contracts.common import Chord, Reason, chord_for, contrast_ratio
from app.curated.contracts.facts import Entry, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style

#: A picture wider than this, and sharp enough, can be a sky instead of a card.
SKY_MIN_ASPECT = 2.0
SKY_MIN_SHARPNESS = 0.32
SKY_MIN_CONTRAST = 0.28


def house_night(style: Style) -> str:
    """The style's own night: the ground a desk prints when its work states no usable art.

    The one reader of the sheet's `colour.night` row, so a caller never spells the token's
    name twice and a designer moves the fallback in one place (D165 law 2).
    """
    return style.tokens.colours["house-night"]


def art_contrast(picture: Picture | None, plane: str | None) -> float:
    """Weighted contrast of one picture's measured colours against its plane.

    A picture that was never measured states no preference; the caller keeps its
    stated order. A decoded palette states one cluster share per colour, so the
    score is what the reader sees across the whole frame, not one sampled pixel.
    """
    if picture is None or not picture.url or plane is None:
        return 0.0
    facts = of(picture)
    palette = facts.palette
    if palette is None:
        return 0.0
    if palette.clusters:
        return sum(
            cluster.share * contrast_ratio(cluster.hex, plane) for cluster in palette.clusters
        )
    return contrast_ratio(palette.ink, plane)


@dataclass(frozen=True)
class Ground:
    """The best picture this entry affords as a plane, with the reason for choosing it."""

    picture: Picture | None
    code: str
    reason: Reason


@dataclass(frozen=True)
class Arrangement:
    """How the day's material is laid out, and why the judge chose it."""

    code: str
    reason: Reason
    lead_bands: int
    wall_size: int


def chord_of(entry: Entry, direction: FormDirection, *, night: str) -> Chord:
    """The entry's own art chord; an unmeasured show falls back to the house night.

    `night` is the style's `colour.night` (the house's own ground), never a constant: a
    show that states no usable art still prints the paper's night, a house colour the judge
    traces like any other, and a designer moves it in the sheet's one row.
    """
    palette: PicturePalette | None = None
    for picture in (entry.banner, entry.picture):
        if picture is not None and of(picture).palette is not None:
            palette = of(picture).palette
            break
    floor = direction.palette.contrast_floor
    spread = direction.palette.spread
    if palette is not None:
        # The measured ink is already floored against the measured night at ingest.
        return Chord(night=palette.night, accent=palette.accent, ink=palette.ink)
    hue = entry.colour or night
    return chord_for(hue, contrast_floor=floor, spread=spread)


def ground_of(entry: Entry) -> Ground:
    """Pick the widest sharp art the entry states: banner, then wide cover, then no art.

    A portrait cover is never stretched into a sky. It keeps its own colour field, which
    the renderer draws from this entry's chord; no flat filler is invented (method §3).
    """
    for picture, code in ((entry.banner, "banner"), (entry.picture, "cover")):
        if picture is None or not picture.url or picture.facts.affordance.refusal == "missing_file":
            continue
        capacity = of(picture).capacity
        width, height = capacity.px_w or 0, capacity.px_h or 0
        aspect = width / height if width and height else 0.0
        sharp = capacity.sharpness if capacity.sharpness is not None else 1.0
        contrast = capacity.contrast if capacity.contrast is not None else 1.0
        wide = aspect >= SKY_MIN_ASPECT or (code == "banner" and aspect >= 1.5)
        if wide and sharp >= SKY_MIN_SHARPNESS and contrast >= SKY_MIN_CONTRAST:
            return Ground(
                picture,
                f"art.sky.{code}",
                Reason(
                    kind="art",
                    code=f"art.sky.{code}",
                    params={
                        "entry_id": entry.entry_id,
                        "aspect": round(aspect, 2),
                        "sharpness": round(sharp, 2),
                    },
                ),
            )
    return Ground(
        None,
        "art.sky.colour_field",
        Reason(
            kind="art",
            code="art.sky.colour_field",
            params={"entry_id": entry.entry_id, "why": "no_wide_sharp_art"},
        ),
    )


def arrange(
    groups: Sequence[tuple[str, Sequence[Entry]]], frame: Frame, floors: Mapping[str, int]
) -> Arrangement:
    """Let the day's art and count choose the arrangement, not a fixed template.

    A wide banner earns immersive bands; a portrait-only lead earns a poster field; a
    crowded day earns gallery sheets with fewer, larger covers. The judge's reason travels
    with the plan, so the page can say what it did without dev prose.
    """
    count = len(groups)
    first = groups[0][1][0] if groups else None
    narrow = frame.width_px < 500
    wide = bool(first and ground_of(first).picture is not None)
    # The shape is the day's (a crowded day earns gallery sheets); the numbers it prints are
    # the plane's rows, so a poster rung or a phone frame is a style value, not a literal.
    lead = floor_of(floors, "lead_bands", 3)
    wall = floor_of(floors, "wall_size", 2)
    if count >= floor_of(floors, "wall_min", 9):
        code = "art.wall_index"
    elif count <= floor_of(floors, "poster_max", 4):
        code = "art.sky_poster" if wide else "art.poster_field"
        lead = min(count, lead)
    else:
        code = "art.sky_bands"
    reason = Reason(
        kind="art",
        code=code,
        params={
            "shows": count,
            "wide_lead": "true" if wide else "false",
            "frame": "phone" if narrow else "a4",
            "lead_bands": lead,
            "wall_size": wall,
        },
    )
    return Arrangement(code, reason, lead, wall)


def floor_of(floors: Mapping[str, int], key: str, default: int) -> int:
    """One typed floor from the rung or the plane token, with a stated default."""
    return int(floors.get(key, default))
