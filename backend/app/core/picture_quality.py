"""What a picture is, measured from its pixels: size, sharpness, contrast, colour, subject.

A newspaper picture desk does not ask a photograph for its dimensions and stop. It asks
whether the negative is sharp, whether it has range, what colour it will put on the page,
and **where the subject is**, so that a crop keeps the face and never cuts it. This module
is that desk: one decode of the file, five measurements, no network, standard Pillow only
(a declared dependency, `pyproject.toml`), and no site's name anywhere.

Every number is a stated fact, never a guess:

- **size** — the file's own `(width, height)`, which closes the gap a header read cannot
  (a JPEG states its size in a header, but a picture the ingest only ever saw 64 kB of was
  never decoded, so a page could be asked for a 300 px file it did not have);
- **sharpness** — the variance of the Laplacian of a grey copy, downscaled to
  `ANALYSIS_PX` on the long side so the number does not depend on the file's size. `1.0`
  is a crisp photograph, `0.0` a blur; `reference_sharpness` states the calibration;
- **contrast** — the grey copy's standard deviation over `CONTRAST_FULL_AT`, so a flat
  file is near `0.0` and a full-range one near `1.0`;
- **colour** — the dominant colour of a small copy, as a hex string, which is the edition
  colour a lead can draw;
- **focus** — the centroid of edge energy, `(x, y)` in `0..1` of the frame. A photograph's
  subject is where the detail is (that is what a crop tool like smartcrop measures), and a
  crop that keeps that point keeps the subject;
- **ink**, **flat** and **edge** — the three numbers the `whole` rule reads, so the page can
  tell lettered art, a chart or cover art from a continuous-tone photograph (ADR-0094
  amendment 03). They are shares of a fixed `WHOLE_PX`-wide grey copy: a near-extreme tone is
  ink, an 8x8 block that does not spread is a flat field, and a strong gradient is an edge. A
  photograph has noise in every block and few extremes; drawn art has both marks. The
  measured desk states the numbers; the rule that reads them lives in the facts.

Nothing here raises for bytes it cannot read: `measure` answers `None`, the way
`core.image_size.size_of` does, because one broken picture must not fail a source.
"""

from __future__ import annotations

import colorsys
import math
from collections import Counter
from dataclasses import dataclass
from io import BytesIO

from .picture_frame import _bands
from .picture_text import text_boxes

#: The long side a picture is analysed at: smaller is faster and coarser, larger is noise.
ANALYSIS_PX = 256

#: The Laplacian variance that puts a picture at 0.63 of the scale. Calibrated on five real
#: corpus photographs (DK0402, `crops/` and `judge.txt`): a sharp file measures a variance
#: near 1000 (0.81), a Gaussian blur of 4 drops it to about 550 (0.60) and a soft frame with
#: a flat sky to 300 (0.39). The first calibration, 220, saturated every real photograph at
#: 0.9 and could not tell a blur from a sharp file at all.
SHARPNESS_REF = 600.0

#: The grey standard deviation that counts as full contrast.
CONTRAST_FULL_AT = 64.0

#: The grey spread below which a frame reads as a void: one tone, no range, nothing to see.
#: Calibrated on the private corpus (live and fullstory 2026-11-16, plain and `-refetched`,
#: 256 unique pictures measured with this desk): three read below the floor — a pale terminal
#: screenshot at 0.120, a flat map capture at 0.217 and a dark rocket still at 0.240 — and
#: every one of the other 253 reads 0.304 or more. The floor sits in that gap. A void is not
#: a missing picture: the file is there and decodes, so the fact is its contrast, and the
#: consumer decides whether it may lead. (The owner's rule, 17 November: a box drawn empty is
#: a defect; the survey is `harness-local/agent-workflow/evidence/dk0402/void-survey.txt`.)
VOID_CONTRAST_AT = 0.28

#: The side of the colour thumbnail; the dominant colour is a fact about the whole frame.
COLOUR_PX = 32

#: The side of the palette thumbnail and the number of buckets it is quantised to. A small
#: copy of the whole frame, not a crop: a night colour must come from every pixel of the art.
PALETTE_PX = 64
PALETTE_BUCKETS = 12
PALETTE_MIN_SHARE = 0.015
PALETTE_FLOOR = 4.5

#: OKLCH facts from the same quantised copy. A colour has to carry some chroma and a real
#: share before it may name the frame's hue; these state what a hue *is*, not how a page
#: looks, so they are measurement constants rather than style data.
KEY_HUE_MIN_C = 0.02
KEY_HUE_MIN_SHARE = 0.10
DARK_SATURATED_MIN_C = 0.035
MAX_CLUSTERS = 8

#: The loudness contour a later flatplan reads: the share of the frame whose OKLCH lightness
#: is under this floor. It is not `ink`, which counts near-extreme *grey* tones.
VALUE_L_BELOW = 0.35

#: The quiet map: a 6x6 grid over the 64 px copy. A cell is quiet when little of it is an
#: edge and it is light enough for ink. Calibrated on the round-3 stills: the Mercedes band
#: has a quiet two-cell column where the study put type; the FAA board has none.
QUIET_GRID = 6
QUIET_EDGE_MAX = 0.20
QUIET_L_MIN = 0.35
#: A dark ground is quiet too: paper ink stands on it. The region's `luma` and its two contrasts
#: say which ink the page may set, so the map does not decide what only the ink can know.
QUIET_L_MAX_DARK = 0.35
#: The word's contrast floor (art direction #2): under this, the region is not a place for type.
TEXT_CONTRAST_FLOOR = 4.5

#: One cell alone is noise, not a place to set type: a region holds at least two cells.
QUIET_MIN_CELLS = 2

#: The house paper's two tones (art direction #1: the house hand never moves). A quiet region
#: states its worst-case contrast against each, so a page picks an ink without decoding.
PAPER_TONE = (242, 238, 228)
INK_TONE = (27, 34, 31)


#: How many quantised colours the dominant-colour search considers.
COLOUR_LEVELS = 16

#: A colour this close to white or black is paper or shadow, not the picture's colour.
COLOUR_FLOOR = 24
COLOUR_CEILING = 231

#: The width of the grey copy the `whole` signal is measured on. Fixed, so the numbers do
#: not depend on the file's size and a 56 px file is comparable with a 5000 px one.
WHOLE_PX = 200

#: The block the flat-field search reads, and the grey spread under which a block is still.
#: A photograph carries sensor noise in every block; a chart, a poster and cover art sit on
#: ground that does not move.
FLAT_BLOCK = 8
FLAT_SPREAD = 3.0

#: The squared spread a still block stays under, as whole numbers. With `n` pixels in the
#: block, `n*Σx² - (Σx)² < FLAT_SPREAD² * n²` is "the variance is under `FLAT_SPREAD`",
#: and it needs no float in the loop.
FLAT_STILL = int(FLAT_SPREAD**2 * (FLAT_BLOCK**2) ** 2)

#: A tone this near black, or this near white, is ink: lettering, line work, a chart's axes.
INK_FLOOR = 16
INK_CEILING = 239

#: A `FIND_EDGES` response above this is an edge: the boundary of a drawn mark.
EDGE_TONE = 48

#: The Laplacian kernel, as Pillow's 3x3 convolution wants it. The offset of 128 keeps the
#: sign: a negative response would otherwise be clipped to zero, and a bright edge would read
#: as detail while a dark one disappeared — which moves the centroid off the subject.
_LAPLACIAN = (0, 1, 0, 1, -4, 1, 0, 1, 0)
_LAPLACIAN_OFFSET = 128

#: The rim the subject search skips: the kernel's own edge response, not the photograph.
_RIM = 2


@dataclass(frozen=True)
class Quality:
    """What one picture states about itself, all measured from its own pixels."""

    px_w: int
    px_h: int
    sharpness: float
    contrast: float
    colour: str | None
    focus_x: float
    focus_y: float
    ink: float
    flat: float
    edge: float
    palette: dict[str, str | float]
    clusters: tuple[dict[str, str | float], ...]
    key_hue: float | None
    darkest_saturated: dict[str, str | float] | None
    quiet_cells: tuple[dict[str, float], ...]
    quiet_region: dict[str, object] | None
    value_weight: float
    #: Whether the file holds more than one frame. Measured from the opened file, before the
    #: first frame is converted: GIF, APNG and animated WEBP all state it in `n_frames`.
    animated: bool
    #: The content's own box inside the file, which sides carry a bar, and its burned-in caption.
    frame: tuple[float, float, float, float] | None
    bars: str | None
    caption: float | None
    caption_top: float | None
    #: The boxes that carry burned-in lettering (a title, a logo, a caption), top to bottom.
    baked_text: tuple[tuple[float, float, float, float], ...]


def measure(body: bytes) -> Quality | None:
    """The picture's measurements, or `None` for bytes that are not a picture Pillow reads."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(BytesIO(body)) as opened:
            animated = int(getattr(opened, "n_frames", 1) or 1) > 1
            opened.load()
            image = opened.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    width, height = image.size
    if width <= 0 or height <= 0:
        return None
    grey = _grey(image)
    sharpness, focus = _sharpness_and_focus(grey)
    ink, flat_fields, edge = _whole(image)
    frame, bars, caption, caption_top = _bands(image)
    quantised = _quantised(image)
    palette = _palette_of(quantised)
    clusters, key_hue, darkest = _clusters(quantised)
    quiet_cells, quiet_region, value_weight = _quiet(quantised)
    return Quality(
        px_w=width,
        px_h=height,
        sharpness=sharpness,
        contrast=_contrast(grey),
        colour=_dominant_colour(image),
        focus_x=focus[0],
        focus_y=focus[1],
        ink=ink,
        flat=flat_fields,
        edge=edge,
        palette=palette,
        clusters=clusters,
        key_hue=key_hue,
        darkest_saturated=darkest,
        quiet_cells=quiet_cells,
        quiet_region=quiet_region,
        value_weight=value_weight,
        animated=animated,
        frame=frame,
        bars=bars,
        caption=caption,
        caption_top=caption_top,
        baked_text=text_boxes(image, edge=EDGE_TONE, ink_floor=INK_FLOOR, ink_ceiling=INK_CEILING),
    )


def is_void(quality: Quality) -> bool:
    """Whether a measured frame is a void: a plate that reads as paper or as shadow.

    One fact, and a calibrated one: a frame with no range carries no photograph, so it cannot
    hold a page. It is not `missing` — the bytes are there and decode — so the picture keeps
    its place in the facts and the page decides whether it may lead.
    """
    return too_flat(quality.contrast)


def too_flat(contrast: float | None) -> bool:
    """`is_void` for a fact that carries the number alone, which is what the page has.

    A consumer reads `Picture.contrast` from the facts, not a `Quality`: the same rule, so
    the desk's verdict and the page's refusal cannot drift apart.
    """
    return contrast is not None and contrast < VOID_CONTRAST_AT


def _grey(image: object) -> object:
    """A grey copy at `ANALYSIS_PX` on its long side: the measure is scale-free."""
    from PIL import Image

    grey = image.convert("L")  # type: ignore[attr-defined]
    long_side = max(grey.size)
    if long_side <= ANALYSIS_PX:
        return grey
    ratio = ANALYSIS_PX / long_side
    size = (max(1, round(grey.width * ratio)), max(1, round(grey.height * ratio)))
    return grey.resize(size, Image.Resampling.BILINEAR)


def _sharpness_and_focus(grey: object) -> tuple[float, tuple[float, float]]:
    """(sharpness 0..1, edge-energy centroid 0..1). One convolution, two facts."""
    from PIL import ImageFilter

    edges = grey.filter(  # type: ignore[attr-defined]
        ImageFilter.Kernel((3, 3), _LAPLACIAN, scale=1, offset=_LAPLACIAN_OFFSET)
    )
    # "L" mode: one byte a pixel, and the offset puts zero at 128, so the sign survives.
    values = [abs(value - _LAPLACIAN_OFFSET) for value in edges.tobytes()]
    if not values:
        return 0.0, (0.5, 0.5)
    width, height = edges.size  # type: ignore[attr-defined]
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    sharpness = 1.0 - math.exp(-variance / SHARPNESS_REF)
    # The frame's own rim answers a convolution too, and a bright ring round the picture pulls
    # the centroid to the middle whatever the photograph is of: the subject is searched for
    # inside a rim the kernel cannot reach.
    total = x = y = 0.0
    for row in range(_RIM, height - _RIM):
        base = row * width
        for column in range(_RIM, width - _RIM):
            value = values[base + column]
            if value == 0:
                continue
            total += value
            x += value * (column + 0.5)
            y += value * (row + 0.5)
    if total <= 0:
        return sharpness, (0.5, 0.5)
    centre = (min(1.0, max(0.0, x / total / width)), min(1.0, max(0.0, y / total / height)))
    return sharpness, centre


def _whole(image: object) -> tuple[float, float, float]:
    """`(ink, flat, edge)`: the shares the `whole` rule reads, on a `WHOLE_PX`-wide copy.

    The copy is fixed so the numbers do not move with the file's size, and the blocks are
    counted in whole numbers so the same picture always gives the same answer. Calibrated on
    the labelled corpus by the phase-1 judge (`evidence/shapes/pixels_judge.py`).
    """
    from PIL import Image, ImageFilter

    grey = image.convert("L")  # type: ignore[attr-defined]
    ratio = WHOLE_PX / grey.width
    # BICUBIC is Pillow's `resize` default and the copy the phase-1 judge made, so its
    # calibrated thresholds transfer unchanged (40 corpus files agree to 0.001).
    thumb = grey.resize((WHOLE_PX, max(1, round(grey.height * ratio))), Image.Resampling.BICUBIC)
    tones = thumb.tobytes()
    ink = sum(1 for tone in tones if tone < INK_FLOOR or tone > INK_CEILING) / max(len(tones), 1)
    blocks = still = 0
    stride = thumb.width
    for y in range(0, thumb.height - FLAT_BLOCK + 1, FLAT_BLOCK):
        for x in range(0, stride - FLAT_BLOCK + 1, FLAT_BLOCK):
            blocks += 1
            total = square = 0
            for row in range(FLAT_BLOCK):
                start = (y + row) * stride + x
                for tone in tones[start : start + FLAT_BLOCK]:
                    total += tone
                    square += tone * tone
            if square * FLAT_BLOCK * FLAT_BLOCK - total * total < FLAT_STILL:
                still += 1
    edges = thumb.filter(ImageFilter.FIND_EDGES).tobytes()
    edge = sum(1 for tone in edges if tone > EDGE_TONE) / max(len(edges), 1)
    return ink, (still / blocks if blocks else 0.0), edge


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


def _contrast(grey: object) -> float:
    """The grey copy's spread, scaled so an ordinary photograph fills most of the range."""
    values = list(grey.tobytes())  # type: ignore[attr-defined]
    if not values:
        return 0.0
    mean = sum(values) / len(values)
    spread = math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))
    return min(1.0, spread / CONTRAST_FULL_AT)


def _quantised(image: object) -> object:
    """One small, quantised copy of the whole frame, shared by every colour fact."""
    from PIL import Image

    small = image.resize((PALETTE_PX, PALETTE_PX), Image.Resampling.BILINEAR)  # type: ignore[attr-defined]
    return small.quantize(colors=PALETTE_BUCKETS).convert("RGB")


def _palette(image: object) -> dict[str, str | float]:
    """The round-3 four tones, unchanged: the look must not move when facts are added."""
    return _palette_of(_quantised(image))


def _palette_of(quantised: object) -> dict[str, str | float]:
    """The picture's own night, accent and ink, from the quantised copy.

    This is the palette capability the form reads as a fact. It makes no layout decision:
    a pastel keeps its hue, a neon keeps its saturation, a monochrome frame stays neutral,
    and a near-black frame lifts its accent until the printed ink clears the contrast floor.
    """
    counts = Counter(quantised.getdata())  # type: ignore[attr-defined]
    total = sum(counts.values()) or 1
    buckets = []
    for (red, green, blue), count in counts.items():
        share = count / total
        if share < PALETTE_MIN_SHARE:
            continue
        hue, lightness, saturation = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
        buckets.append((share, hue, lightness, saturation))
    if not buckets:
        return {"night": "#10141c", "accent": "#9aa5b4", "ink": "#f2ecdd", "chroma": 0.0}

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
    return {"night": night, "accent": accent, "ink": ink, "chroma": round(chroma, 3)}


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


def _quantised_counts(quantised: object) -> list[tuple[tuple[int, int, int], int]]:
    """The colour buckets of one copy, with the smallest dropped as noise."""
    counts = Counter(quantised.getdata())  # type: ignore[attr-defined]
    total = sum(counts.values()) or 1
    return [
        (colour, count) for colour, count in counts.items() if count / total >= PALETTE_MIN_SHARE
    ]


def _clusters(
    quantised: object,
) -> tuple[tuple[dict[str, str | float], ...], float | None, dict[str, str | float] | None]:
    """Up to eight colour clusters, the frame's usable hue and its darkest saturated tone."""
    total = quantised.width * quantised.height  # type: ignore[attr-defined]
    buckets: list[tuple[float, float, float, float, tuple[int, int, int]]] = []
    for colour, count in _quantised_counts(quantised):
        lightness, chroma, hue = _oklch(colour)
        buckets.append((count / total, chroma, hue, lightness, colour))
    clusters = [
        {
            "hex": "#" + "".join(f"{channel:02x}" for channel in colour),
            "share": round(share, 3),
            "L": round(lightness, 3),
            "C": round(chroma, 3),
            "H": round(hue, 3) % 360.0,
        }
        for share, chroma, hue, lightness, colour in buckets
    ]
    ordered = tuple(sorted(clusters, key=lambda cluster: -float(cluster["share"]))[:MAX_CLUSTERS])
    usable = [b for b in buckets if b[1] >= KEY_HUE_MIN_C and b[0] >= KEY_HUE_MIN_SHARE]
    key = max(usable, key=lambda bucket: (bucket[1], bucket[0]))[2] if usable else None
    saturated = [b for b in buckets if b[1] >= DARK_SATURATED_MIN_C]
    darkest = min(saturated, key=lambda bucket: (bucket[3], -bucket[0])) if saturated else None
    dark_cluster: dict[str, str | float] | None = None
    if darkest is not None:
        share, chroma, hue, lightness, colour = darkest
        dark_cluster = {
            "hex": "#" + "".join(f"{channel:02x}" for channel in colour),
            "share": round(share, 3),
            "L": round(lightness, 3),
            "C": round(chroma, 3),
            "H": round(hue, 3) % 360.0,
        }
    return ordered, key, dark_cluster


def _quiet(
    quantised: object,
) -> tuple[tuple[dict[str, float], ...], dict[str, object] | None, float]:
    """The 6x6 `(edge, L)` map, its largest quiet rectangle and the frame's value weight.

    All three come from the quantised copy the palette already made: a second decode of the
    bytes would let the map and the palette disagree about the same photograph.
    """
    from PIL import ImageFilter

    edges = quantised.convert("L").filter(ImageFilter.FIND_EDGES)  # type: ignore[attr-defined]
    edge_values = list(edges.getdata())  # type: ignore[attr-defined]
    colours = list(quantised.getdata())  # type: ignore[attr-defined]
    lightness = {colour: _oklch(colour)[0] for colour in set(colours)}
    values = [lightness[colour] for colour in colours]
    value_weight = sum(value < VALUE_L_BELOW for value in values) / max(len(values), 1)

    cells: list[dict[str, float]] = []
    quiet: list[bool] = []
    #: Each cell's own 1st and 99th luminance percentile: a region's worst case is the worst of
    #: its cells, so a mixed rectangle cannot pass on its average.
    lows: list[float] = []
    highs: list[float] = []
    means: list[float] = []
    for row in range(QUIET_GRID):
        top = row * PALETTE_PX // QUIET_GRID
        bottom = (row + 1) * PALETTE_PX // QUIET_GRID
        for column in range(QUIET_GRID):
            left = column * PALETTE_PX // QUIET_GRID
            right = (column + 1) * PALETTE_PX // QUIET_GRID
            indexes = [y * PALETTE_PX + x for y in range(top, bottom) for x in range(left, right)]
            density = sum(edge_values[index] > EDGE_TONE for index in indexes) / max(
                len(indexes), 1
            )
            mean = sum(values[index] for index in indexes) / max(len(indexes), 1)
            lumas = sorted(_luminance(colours[index]) for index in indexes)
            lows.append(lumas[max(0, round(len(lumas) * 0.01) - 1)])
            highs.append(lumas[min(len(lumas) - 1, round(len(lumas) * 0.99))])
            means.append(mean)
            cells.append({"edge": round(density, 3), "L": round(mean, 3)})
            quiet.append(
                density < QUIET_EDGE_MAX and (mean >= QUIET_L_MIN or mean <= QUIET_L_MAX_DARK)
            )

    best: tuple[int, int, int, int] | None = None
    best_stats: tuple[float, float, float] | None = None
    for top in range(QUIET_GRID):
        for left in range(QUIET_GRID):
            for bottom in range(top, QUIET_GRID):
                for right in range(left, QUIET_GRID):
                    if not all(
                        quiet[y * QUIET_GRID + x]
                        for y in range(top, bottom + 1)
                        for x in range(left, right + 1)
                    ):
                        continue
                    area = (bottom - top + 1) * (right - left + 1)
                    if area < QUIET_MIN_CELLS:
                        continue
                    if best is not None and area <= (best[2] - best[0] + 1) * (
                        best[3] - best[1] + 1
                    ):
                        continue
                    inside = [
                        y * QUIET_GRID + x
                        for y in range(top, bottom + 1)
                        for x in range(left, right + 1)
                    ]
                    low = min(lows[index] for index in inside)
                    high = max(highs[index] for index in inside)
                    luma = sum(means[index] for index in inside) / len(inside)
                    # The two inks' worst case: paper ink meets the brightest pixel, ink the
                    # darkest. A rectangle that clears neither floor is not a place for type.
                    light = _ratio(_luminance(PAPER_TONE), high)
                    dark = _ratio(low, _luminance(INK_TONE))
                    if max(light, dark) < TEXT_CONTRAST_FLOOR:
                        continue
                    best = (top, left, bottom, right)
                    best_stats = (luma, light, dark)
    region: dict[str, object] | None = None
    if best is not None and best_stats is not None:
        top, left, bottom, right = best
        luma, light, dark = best_stats
        region = {
            "share": round((bottom - top + 1) * (right - left + 1) / QUIET_GRID**2, 3),
            "box": (
                left / QUIET_GRID,
                top / QUIET_GRID,
                (right + 1) / QUIET_GRID,
                (bottom + 1) / QUIET_GRID,
            ),
            "luma": round(luma, 3),
            "contrast_light": light,
            "contrast_dark": dark,
        }
    return tuple(cells), region, round(value_weight, 3)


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


def _dominant_colour(image: object) -> str | None:
    """The most common colour that is neither paper nor shadow, as `#rrggbb`."""
    from PIL import Image

    small = image.resize((COLOUR_PX, COLOUR_PX), Image.Resampling.BILINEAR)  # type: ignore[attr-defined]
    counted: dict[tuple[int, int, int], int] = {}
    pixels = small.tobytes()  # type: ignore[attr-defined]  # three bytes per pixel, mode "RGB"
    for index in range(0, len(pixels), 3):
        red, green, blue = pixels[index], pixels[index + 1], pixels[index + 2]
        if min(red, green, blue) >= COLOUR_CEILING or max(red, green, blue) <= COLOUR_FLOOR:
            continue
        key = (red // 16 * 16, green // 16 * 16, blue // 16 * 16)
        counted[key] = counted.get(key, 0) + 1
    if not counted:
        return None
    red, green, blue = max(counted.items(), key=lambda item: item[1])[0]
    return f"#{red:02x}{green:02x}{blue:02x}"
