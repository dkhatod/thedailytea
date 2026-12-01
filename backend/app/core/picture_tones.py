"""What colour a picture lends a page: its palette, and the two tones a page may print.

ADR-0113 §1 and §2. `core.picture_quality` measures a picture — its size, sharpness, focus and
the marks that tell a photograph from drawn art. This module answers the second question,
and only that one: **which colours does the frame state, and which of them may print?**

The round-3 three (`night`, `accent`, `ink`) keep their bytes: a look that moved when facts
were added would repaint every edition. Beside them the frame states two tones of one hue —
`vivid` (the swatch as printed) and `deep` (the same hue walked down until it clears 4.5:1 on
the house paper) — and the share of the frame that is a white sweep or a sky. Only a swatch
the eye reads as colour votes, and a large low-chroma blue above the horizon is the weather,
not the work: it never lends a page its accent (the eye study, rule 2).

No layout decision lives here, and no site's name.
"""

from __future__ import annotations

import colorsys
import math
from collections import Counter

#: The side of the palette thumbnail and the number of buckets it is quantised to. A small
#: copy of the whole frame, not a crop: a night colour must come from every pixel of the art.
PALETTE_MIN_SHARE = 0.015
PALETTE_FLOOR = 4.5

#: The two tones a page may print from a picture (ADR-0113 §1), measured on the same copy.
#: A visible chromatic vote is a bucket the eye reads as coloured: OKLCH chroma on this
#: perceptual wheel, where 0.10 is the eye study's Mercedes blue and 0.22 its acid yellow.
#: The eye study's own prototype scored HLS chroma (a different wheel, a different scale);
#: these constants are calibrated on the same two frames in OKLCH, and the sky rule below
#: is what keeps the car's window out of the vote.
VIVID_MIN_C = 0.10
VIVID_MIN_SHARE = PALETTE_MIN_SHARE

#: A large low-chroma blue that sits above the horizon line is sky, not the work's colour
#: (eye study, rule 2). The band is HLS hue, the wheel `_palette_of` already reads.
SKY_HUE = (0.50, 0.72)
SKY_MAX_C = 0.16
SKY_MIN_SHARE = 0.12

#: The paper a deep tone is solved against (the house paper, art direction #1).
PAPER_HEX = "#f6f2e9"

#: A product shot on a white sweep: near-white, near-neutral pixels, as a share of the frame.
WHITE_MIN_CHANNEL = 191
WHITE_MAX_SPREAD = 28
#: The sRGB -> Oklab matrices. Three lines of arithmetic, no colour dependency. A hue in
#: this wheel is not an HLS hue (blue is about 253°, not 209°), so a comparison with the
#: study's sampled hue must convert the study angle first.
_OKLAB_FROM_LINEAR = (
    (0.4122214708, 0.5363325363, 0.0514459929),
    (0.2119034982, 0.6806995451, 0.1073969566),
    (0.0883024619, 0.2817188376, 0.6299787005),
)
_OKLAB_FROM_LMS = (
    (0.2104542553, 0.7936177850, -0.0040720468),
    (1.9779984951, -2.4285922050, 0.4505937099),
    (0.0259040371, 0.7827717662, -0.8086757660),
)


def _luminance(rgb: tuple[int, int, int]) -> float:
    """A colour's WCAG relative luminance, the scale a contrast ratio is stated on."""

    def channel(value: int) -> float:
        share = value / 255
        return share / 12.92 if share <= 0.03928 else ((share + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2])


def _ratio(one: float, other: float) -> float:
    """The WCAG contrast ratio of two relative luminances, lightest first."""
    lighter, darker = sorted((one, other), reverse=True)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def _hex_palette(hue: float, lightness: float, saturation: float) -> str:
    red, green, blue = colorsys.hls_to_rgb(hue, min(1.0, max(0.0, lightness)), saturation)
    channels = (round(max(0, min(255, value * 255))) for value in (red, green, blue))
    return "#" + "".join(f"{value:02x}" for value in channels)


def _contrast_hex(one: str, other: str) -> float:
    """Two hex colours' WCAG ratio; `_luminance` and `_ratio` state the one rule."""
    return _ratio(_luminance(_hex_rgb(one)), _luminance(_hex_rgb(other)))


def _hex_rgb(colour: str) -> tuple[int, int, int]:
    """Six hex digits behind a hash, as three channels."""
    return (int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16))


def _oklch(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    """OKLCH `(L, C, H)` of one sRGB colour, with L and H in 0..1 and 0..360."""
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in (channel / 255 for channel in rgb)
    ]
    lms = [
        math.pow(
            max(0.0, sum(weight * value for weight, value in zip(row, linear, strict=True))), 1 / 3
        )
        for row in _OKLAB_FROM_LINEAR
    ]
    lightness, a, b = (
        sum(weight * value for weight, value in zip(row, lms, strict=True))
        for row in _OKLAB_FROM_LMS
    )
    return (
        min(1.0, max(0.0, lightness)),
        math.hypot(a, b),
        math.degrees(math.atan2(b, a)) % 360.0,
    )


def _palette_of(quantised: object) -> dict[str, str | float]:
    """The picture's own night, accent and ink, from the quantised copy.

    This is the palette capability the form reads as a fact. It makes no layout decision:
    a pastel keeps its hue, a neon keeps its saturation, a monochrome frame stays neutral,
    and a near-black frame lifts its accent until the printed ink clears the contrast floor.

    Beside those three round-3 tones it states the two tones a page may print and why
    (ADR-0113 §1): `vivid` (the swatch as printed), `deep` (the same hue, solved until it
    clears 4.5:1 on the house paper), their `vivid_source` hex, `vivid_share`, `vivid_hue`
    and the frame's `white_share`. A frame whose only large colour is sky states no hue:
    `sky_share` says how much of it was read as sky, and a page that wants an accent falls
    back to ink rather than printing the weather.
    """
    pixels = list(quantised.getdata())  # type: ignore[attr-defined]
    width = quantised.width  # type: ignore[attr-defined]
    height = quantised.height  # type: ignore[attr-defined]
    total = len(pixels) or 1
    counts = Counter(pixels)
    rows: Counter[tuple[int, int, int]] = Counter()
    for index, colour in enumerate(pixels):
        rows[colour] += index // max(width, 1)
    white_share = sum(1 for colour in pixels if _is_white(colour)) / total
    buckets: list[tuple[float, float, float, float, tuple[int, int, int]]] = []
    for (red, green, blue), count in counts.items():
        share = count / total
        if share < PALETTE_MIN_SHARE:
            continue
        hue, lightness, saturation = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
        buckets.append((share, hue, lightness, saturation, (red, green, blue)))
    if not buckets:
        return {
            "night": "#10141c",
            "accent": "#9aa5b4",
            "ink": "#f2ecdd",
            "chroma": 0.0,
            "white_share": round(white_share, 3),
            "sky_share": 0.0,
        }

    chroma = max(bucket[3] for bucket in buckets)
    dark = [bucket for bucket in buckets if bucket[3] >= 0.12] or buckets
    # A nocturne takes its night from the coolest dark hue the work actually has. A warm
    # sky still has a blue upper register; choosing it keeps the ground a night, not olive.
    cool = [bucket for bucket in dark if 0.48 <= bucket[1] <= 0.72]
    night_bucket = min(cool or dark, key=lambda bucket: bucket[2] + 0.08 * bucket[3])
    loud = [bucket for bucket in buckets if 0.22 < bucket[2] < 0.92] or buckets
    accent_bucket = max(loud, key=lambda bucket: bucket[0] * (0.25 + bucket[3]))

    night = _hex_palette(
        night_bucket[1], 0.10 + 0.02 * (1 - chroma), min(1.0, max(night_bucket[3], 0.18) * 0.9)
    )
    accent_sat = max(0.30, min(1.0, accent_bucket[3] + 0.06))
    accent_light = accent_bucket[2]
    if accent_light < 0.45:
        accent_light = 0.62
    for step in range(41):
        candidate = _hex_palette(accent_bucket[1], min(0.92, accent_light + step / 100), accent_sat)
        if _contrast_hex(candidate, night) >= PALETTE_FLOOR:
            accent = candidate
            break
    else:
        accent = "#f2ecdd"
    ink = _hex_palette(accent_bucket[1], 0.95, min(0.14, max(chroma, 0.04) * 0.2))
    if _contrast_hex(ink, night) < PALETTE_FLOOR:
        ink = "#ffffff"
    tones: dict[str, str | float] = {
        "night": night,
        "accent": accent,
        "ink": ink,
        "chroma": round(chroma, 3),
        "white_share": round(white_share, 3),
    }
    sky_share = 0.0
    voting: list[tuple[float, float, float, float, tuple[int, int, int]]] = []
    for bucket in buckets:
        share, hue, _light, _sat, colour = bucket
        laboratory_chroma = _oklch(colour)[1]
        mean_row = rows[colour] / max(counts[colour], 1)
        if (
            SKY_HUE[0] <= hue <= SKY_HUE[1]
            and laboratory_chroma < SKY_MAX_C
            and mean_row < height / 3
        ):
            # Sky: a large low-chroma blue above the horizon. It is the weather, not the work.
            sky_share += share
            continue
        if laboratory_chroma >= VIVID_MIN_C and share >= VIVID_MIN_SHARE:
            voting.append(bucket)
    tones["sky_share"] = round(sky_share, 3)
    if voting:
        winner = max(voting, key=lambda bucket: _oklch(bucket[4])[1] ** 2 * bucket[0] ** 0.3)
        vivid, deep = tones_for(_hex(winner[4]))
        tones |= {
            "vivid": vivid,
            "deep": deep,
            "vivid_source": _hex(winner[4]),
            "vivid_share": round(winner[0], 3),
            "vivid_hue": round(_oklch(winner[4])[2], 3),
        }
    return tones


def tones_for(hex_source: str) -> tuple[str, str]:
    """One colour's two printable tones: the vivid as printed, the deep that clears the paper.

    ADR-0113 §1. The vivid keeps the swatch's hue and never prints flatter than a page can
    see; the deep walks the same hue down until it clears 4.5:1 against the house paper, so
    a drop cap, a rule or a word in the article's colour is readable wherever it lands.
    """
    red, green, blue = (channel / 255 for channel in _hex_rgb(hex_source))
    hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
    vivid = _hex_palette(hue, max(lightness, 0.60), max(saturation, 0.55))
    deep_lightness = lightness
    for _step in range(41):
        candidate = _hex_palette(hue, max(0.05, deep_lightness), max(saturation, 0.55))
        if _contrast_hex(candidate, PAPER_HEX) >= PALETTE_FLOOR:
            return vivid, candidate
        deep_lightness -= 0.03
    return vivid, _hex_palette(hue, 0.05, max(saturation, 0.55))


def _is_white(rgb: tuple[int, int, int]) -> bool:
    """Whether one pixel is paper: near-white and near-neutral, a product shot's sweep."""
    return min(rgb) > WHITE_MIN_CHANNEL and max(rgb) - min(rgb) < WHITE_MAX_SPREAD


def _hex(rgb: tuple[int, int, int]) -> str:
    """Three channels as the printer's hex."""
    return "#" + "".join(f"{max(0, min(255, value)):02x}" for value in rgb)
