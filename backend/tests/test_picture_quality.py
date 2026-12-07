"""The picture desk: sharpness, contrast, colour, focus — measured from pixels, judged outside.

The judge is not this file's opinion: a photograph is degraded three ways (blur, downscale
then upscale, JPEG crush) and the sharpness score must fall, monotonically; a crop must keep
the point the measure calls the subject; and the real photographs themselves were checked by
eye (`harness-local/agent-workflow/evidence/dk0402/crops/`, `judge.txt`).

Synthetic frames are generated with Pillow, so these tests never touch the network.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.core.picture_quality import (
    SHARPNESS_REF,
    VOID_CONTRAST_AT,
    Quality,
    is_void,
    measure,
)
from app.curated.facts.pictures import can_dominate, safe_crop, sized

#: The saved 28 Nov 2026 AniList assets the one real-art palette test reads.
ANILIST_ASSETS = (
    Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "anilist" / "assets"
)

requires_corpus = pytest.mark.skipif(
    not ANILIST_ASSETS.is_dir(),
    reason="the private corpus is absent; harness-local/ is untracked",
)


def frame(
    size: tuple[int, int] = (1024, 768), subject: tuple[float, float] = (0.3, 0.3)
) -> Image.Image:
    """A photograph-shaped frame: texture everywhere, a detailed subject where asked."""
    image = Image.new("RGB", size, (208, 198, 176))
    draw = ImageDraw.Draw(image)
    # Texture in the lower right only, so the frame has one place where the detail is.
    for x in range(size[0] // 2, size[0], 7):
        draw.line(((x, size[1] // 2), (size[0] - x, size[1])), fill=(150, 160, 170), width=1)
    for y in range(size[1] // 2, size[1], 11):
        draw.line(((size[0] // 2, y), (size[0], y)), fill=(120, 110, 100), width=1)
    centre = (round(subject[0] * size[0]), round(subject[1] * size[1]))
    radius = min(size) // 6
    draw.ellipse(
        (
            centre[0] - radius,
            centre[1] - radius,
            centre[0] + radius,
            centre[1] + radius,
        ),
        fill=(40, 30, 25),
        outline=(255, 255, 255),
        width=6,
    )
    for offset in range(-radius, radius, 9):
        draw.line(
            (
                (centre[0] - radius, centre[1] + offset),
                (centre[0] + radius, centre[1] + offset),
            ),
            fill=(180, 160, 140),
            width=2,
        )
    return image


def encoded(image: Image.Image, quality: int = 95) -> bytes:
    out = BytesIO()
    image.save(out, format="JPEG", quality=quality)
    return out.getvalue()


def score(body: bytes) -> float:
    measured = measure(body)
    assert measured is not None
    return measured.sharpness


def test_a_blur_lowers_sharpness_monotonically() -> None:
    """The outside judge: the score must fall at every step of a blur ladder, not wander."""
    picture = frame()
    scores = [
        score(encoded(picture.filter(ImageFilter.GaussianBlur(radius))))
        for radius in (0, 1, 2, 4, 8)
    ]
    assert scores == sorted(scores, reverse=True), scores
    assert scores[0] - scores[-1] > 0.1, scores


def test_a_downscaled_then_upscaled_picture_is_less_sharp() -> None:
    picture = frame()
    small = picture.resize((picture.width // 4, picture.height // 4), Image.Resampling.BILINEAR)
    crushed = small.resize(picture.size, Image.Resampling.BICUBIC)
    assert score(encoded(crushed)) < score(encoded(picture))


def test_a_jpeg_crushed_picture_is_never_sharper_than_the_original() -> None:
    picture = frame()
    assert score(encoded(picture, quality=10)) <= score(encoded(picture)) + 0.02


def test_a_flat_picture_has_no_contrast_and_cannot_dominate() -> None:
    """A uniform file reads a Laplacian variance all of its own (its JPEG blocks), so the
    contrast floor is what stops a flat plate: `can_dominate` refuses it."""
    flat = Image.new("RGB", (1600, 1000), (120, 120, 120))
    measured = measure(encoded(flat))
    assert measured is not None
    assert measured.contrast < 0.05
    picture = sized(
        url="https://cdn.test/flat.jpg",
        width=measured.px_w,
        height=measured.px_h,
        sharpness=measured.sharpness,
        contrast=measured.contrast,
    )
    assert picture is not None and can_dominate(picture) is False


def test_the_size_is_the_files_own_and_the_colour_is_the_common_one() -> None:
    measured = measure(encoded(frame((1600, 900))))
    assert measured is not None
    assert (measured.px_w, measured.px_h) == (1600, 900)
    assert measured.colour is not None and measured.colour.startswith("#")


def test_the_focus_lands_near_the_detail() -> None:
    """One busy patch on a plain frame: the centroid of edge energy must find it."""
    image = Image.new("RGB", (1200, 900), (206, 198, 180))
    draw = ImageDraw.Draw(image)
    left, top = round(0.2 * 1200), round(0.3 * 900)
    for offset in range(0, 220, 6):
        draw.line(((left, top + offset), (left + 220, top + offset)), fill=(30, 30, 30), width=2)
    measured = measure(encoded(image))
    assert measured is not None
    assert abs(measured.focus_x - 0.29) < 0.12, measured.focus_x
    assert abs(measured.focus_y - 0.42) < 0.12, measured.focus_y


@pytest.mark.parametrize("aspect", [0.8, 1.0, 1.5, 2.4])
@pytest.mark.parametrize(("x", "y"), [(0.0, 0.0), (0.5, 0.5), (1.0, 1.0), (0.15, 0.85)])
def test_a_crop_never_cuts_the_subject(aspect: float, x: float, y: float) -> None:
    picture = sized(url="https://cdn.test/a.jpg", width=1600, height=1000, focus_x=x, focus_y=y)
    assert picture is not None
    box = safe_crop(picture, aspect)
    assert box[0] <= x <= box[2] and box[1] <= y <= box[3], box
    assert 0.0 <= box[0] < box[2] <= 1.0 and 0.0 <= box[1] < box[3] <= 1.0, box


def test_a_crop_that_states_no_focus_is_centred() -> None:
    picture = sized(url="https://cdn.test/a.jpg", width=1600, height=1000)
    assert picture is not None
    box = safe_crop(picture, 1.0)
    assert box[1] == 0.0 and box[3] == 1.0
    assert (box[0] + box[2]) / 2 == pytest.approx(0.5, abs=0.01)


def test_dominance_now_reads_the_real_size_and_the_sharpness() -> None:
    """A picture the header read could not size dominates once its pixels are measured."""
    wide = sized(url="https://cdn.test/a.jpg", width=1600, height=1000, sharpness=0.7)
    soft = sized(url="https://cdn.test/b.jpg", width=1600, height=1000, sharpness=0.1)
    assert wide is not None and can_dominate(wide) is True
    assert soft is not None and can_dominate(soft) is False
    assert SHARPNESS_REF > 0


def test_a_measured_payload_becomes_the_pictures_facts() -> None:
    """Ingest writes what it measured; the builder only reads it (`facts.pictures.sized`)."""
    picture = sized(
        url="https://cdn.test/a.jpg",
        width=1200,
        height=800,
        sharpness=0.66,
        contrast=0.71,
        focus_x=0.42,
        focus_y=0.58,
        colour="#8090a0",
    )
    assert picture is not None
    assert (picture.sharpness, picture.contrast) == (0.66, 0.71)
    assert (picture.focus_x, picture.focus_y) == (0.42, 0.58)
    assert picture.colour == "#8090a0"
    assert picture.aspect == "3:2"


def test_a_void_is_a_frame_with_no_range() -> None:
    """A plate that reads as paper: a flat field has no range, whatever its tone.

    The floor is calibrated on the private corpus (four 2026-11-16 files, 256 unique
    pictures): three read below it — a pale terminal screenshot (0.120), a flat map capture
    (0.217) and a dark rocket still (0.240) — and all 253 others read 0.304 or more. A void
    is not a missing picture: the file is there, so the fact is its contrast.
    """
    flat = Image.new("RGB", (2040, 1360), (16, 64, 140))
    flat_measured = measure(encoded(flat))
    assert flat_measured is not None
    assert is_void(flat_measured) is True

    pale = Image.new("RGB", (1771, 726), (255, 255, 255))
    draw = ImageDraw.Draw(pale)
    for y in range(20, 700, 18):
        draw.line(((40, y), (900, y)), fill=(60, 60, 60), width=2)
    pale_measured = measure(encoded(pale))
    assert pale_measured is not None
    assert is_void(pale_measured) is True


def test_a_photograph_is_never_a_void() -> None:
    """The floor must keep every real frame, including a soft or a pale one."""
    measured = measure(encoded(frame()))
    assert measured is not None
    assert is_void(measured) is False
    assert measured.contrast > VOID_CONTRAST_AT


#: The `whole` rule the phase-1 judge scored on 40 labelled corpus pictures (Shapes report
#: §5): `ink ≥ 0.2 or (edge ≥ 0.12 and flat ≥ 0.35)`. Step 0 states the three numbers; the
#: rule is read here so the desk's numbers and the evidence cannot drift apart.
def whole(measured: Quality) -> bool:
    return measured.ink >= 0.2 or (measured.edge >= 0.12 and measured.flat >= 0.35)


def poster(size: tuple[int, int] = (400, 500), ink_rows: float = 0.42) -> Image.Image:
    """Lettering on paper: rows of short thick marks over a plain ground, the rest still."""
    image = Image.new("RGB", size, (250, 248, 242))
    draw = ImageDraw.Draw(image)
    step = size[0] / 400
    y = 28 * step
    while y < size[1] * ink_rows:
        x = 28 * step
        while x < size[0] - 28 * step:
            draw.rectangle((x, y, x + 7 * step, y + 1.5 * step), fill=(14, 14, 16))
            x += 11 * step
        y += 9 * step
    return image


def grain(size: tuple[int, int] = (300, 200), spread: float = 18) -> Image.Image:
    """Continuous tone: noise in every block, no flat ground.

    A photograph's own texture is what the flat-field signal reads; `effect_noise` is a
    stand-in for it, and the point is only that no 8x8 block is still.
    """
    return Image.effect_noise(size, spread).convert("RGB")


def test_a_lettered_poster_reads_flat_ground_and_edges() -> None:
    """Drawn art's marks: ground that does not move, and boundaries that do.

    `ink` counts near-extreme tones, so on paper it is the paper as much as the lettering;
    the two marks that separate the kinds are a still block and an edge (report §5).
    """
    measured = measure(encoded(poster()))
    assert measured is not None
    assert measured.flat > 0.5, measured.flat
    assert measured.edge > 0.12, measured.edge
    assert measured.ink > 0.05, measured.ink
    assert whole(measured) is True


def test_a_photograph_reads_no_flat_ground() -> None:
    """The signal's false-positive cost: a continuous-tone frame must not read as art."""
    measured = measure(encoded(grain()))
    assert measured is not None
    assert measured.flat < 0.05, measured.flat
    assert measured.edge > 0.12, measured.edge
    assert whole(measured) is False


def test_a_still_frame_with_no_edges_is_not_graphic_art() -> None:
    """A flat field is the opposite of art: a still block alone must never flag a picture."""
    measured = measure(encoded(Image.new("RGB", (400, 300), (120, 120, 120))))
    assert measured is not None
    assert measured.flat > 0.95, measured.flat
    assert measured.edge < 0.05, measured.edge
    assert whole(measured) is False


def test_the_whole_numbers_do_not_depend_on_the_files_size() -> None:
    """A 200 px file and a 1200 px file of the same art read the same: the copy is fixed."""
    small = measure(encoded(poster((400, 500))))
    large = measure(encoded(poster((1200, 1500))))
    assert small is not None and large is not None
    assert abs(small.flat - large.flat) < 0.1, (small.flat, large.flat)
    assert abs(small.ink - large.ink) < 0.1, (small.ink, large.ink)
    assert abs(small.edge - large.edge) < 0.1, (small.edge, large.edge)
    assert whole(small) is True and whole(large) is True


def test_a_measured_picture_states_its_whole_numbers() -> None:
    """Step 0 states the numbers on the facts; the rule that reads them lands in step 1."""
    measured = measure(encoded(poster()))
    assert measured is not None
    picture = sized(
        url="https://cdn.test/a.jpg",
        width=measured.px_w,
        height=measured.px_h,
        ink=measured.ink,
        flat=measured.flat,
        edge=measured.edge,
    )
    assert picture is not None
    assert (picture.ink, picture.flat, picture.edge) == (
        measured.ink,
        measured.flat,
        measured.edge,
    )
    unmeasured = sized(url="https://cdn.test/b.jpg")
    assert unmeasured is not None
    assert (unmeasured.ink, unmeasured.flat, unmeasured.edge) == (None, None, None)


@requires_corpus
def test_palette_from_real_art_covers_four_extremes() -> None:
    """Pastel, neon, near-monochrome and near-black art each give a readable chord.

    The four frames are real AniList assets from the saved 28 Nov 2026 capture. No image is
    invented: the desk measures the same bytes the reader will draw.
    """
    from app.curated.contracts.common import contrast_ratio

    assets = ANILIST_ASSETS
    cases = {
        "207191": "pastel",  # pale sky and hair
        "206949": "neon",  # pink and cyan
        "199068": "mono",  # red, white and near-black
        "213457": "near_black",  # a red-lit night
    }
    nights: set[str] = set()
    for media_id, label in cases.items():
        matches = sorted(assets.glob(f"{media_id}-*"))
        assert matches, f"{label}: no saved asset"
        measured = measure(matches[0].read_bytes())
        assert measured is not None and measured.palette
        palette = measured.palette
        night, accent, ink = (str(palette[key]) for key in ("night", "accent", "ink"))
        assert contrast_ratio(night, accent) >= 4.5, label
        assert contrast_ratio(night, ink) >= 4.5, label
        nights.add(night)
    assert len(nights) >= 3, "four different works must not collapse to one flat night"
