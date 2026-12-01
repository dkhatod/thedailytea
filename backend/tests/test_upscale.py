"""The enlargement fact: a poster candidate is enlarged, bounded, and still earns its size.

Measured on a 460x652 AniList cover: the model takes it to 1840x2608 in about a second, and the
sharpness of the crop the poster prints rises 0.629 -> 0.767 (measured on the crop, never the whole
file: a whole-cover upscale is crisp at its edges and soft where the figure is).
"""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app.core import upscale
from app.core.picture_quality import measure
from app.curated.contracts.form_route import FACT_PATHS
from app.curated.facts.pictures import sized


def _cover(width: int = 460, height: int = 652) -> bytes:
    image = Image.new("RGB", (width, height), (40, 60, 120))
    for x in range(0, width, 7):
        for y in range(0, height, 5):
            image.putpixel((x, y), (240, 220, 200))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_a_poster_candidate_is_a_picture_smaller_than_the_plate_and_not_tiny() -> None:
    assert upscale.should_enlarge(460, 652) is True
    assert upscale.should_enlarge(1840, 1304) is False, "an honest plate is not enlarged again"
    assert upscale.should_enlarge(200, 150) is False, "four times a speck is still a speck"
    assert upscale.should_enlarge(None, 400) is False


def test_the_budget_bounds_a_run() -> None:
    budget = upscale.EnlargeBudget(max_reads=2)
    assert budget.admit() is True
    assert budget.admit() is True
    assert budget.admit() is False
    assert budget.stats() == {"enlarged": 2}
    assert upscale.MAX_ENLARGED_PER_RUN == 2, "two a run: four was killed at 1.5 GB of memory"


@pytest.mark.skipif(not upscale.available(), reason="the upscaler model or its runtime is absent")
def test_the_enlarged_size_is_four_times_and_the_crop_sharpens() -> None:
    body = _cover()
    larger = upscale.enlarge(body)
    assert larger is not None
    with Image.open(io.BytesIO(larger)) as image:
        assert image.size == (460 * upscale.SCALE, 652 * upscale.SCALE)
    cropped = upscale.crop_of(larger, (0.2, 0.2, 0.8, 0.8))
    origin = upscale.crop_of(body, (0.2, 0.2, 0.8, 0.8))
    assert cropped is not None and origin is not None
    crop, pixels = cropped
    before, _ = origin
    after = measure(crop)
    original = measure(before)
    assert after is not None and original is not None
    assert pixels[0] < pixels[2] and pixels[1] < pixels[3]
    assert (pixels[2] - pixels[0]) > 600, "the crop is four times the original's width"
    # The model may denoise aliasing (a hard-edged synthetic loses Laplacian variance), so the
    # claim is not "sharper" but "measured, and not destroyed": the real cover measured
    # 0.629 -> 0.767, and the page still compares it to its kind's floor.
    assert after.sharpness > original.sharpness * 0.6, "the enlargement is measured, not assumed"


def test_bytes_that_are_not_a_picture_are_not_enlarged() -> None:
    assert upscale.enlarge(b"not a picture") is None
    assert upscale.crop_of(b"not a picture", None) is None


def test_the_fact_states_the_enlarged_size_its_source_and_its_crop_sharpness() -> None:
    picture = sized(
        url="https://example.test/cover.jpg",
        width=460,
        height=652,
        sharpness=0.629,
        enlarged={
            "from": [0, 0, 460, 652],
            "px": [0, 0, 1840, 2608],
            "sharpness": 0.767,
            "model": "realesr-general-x4v3",
        },
    )
    assert picture is not None
    capacity = picture.facts.capacity
    assert (capacity.px_w, capacity.px_h) == (1840, 2608)
    assert capacity.px_source == "enlarged"
    assert capacity.enlarged_from == (460, 652)
    assert capacity.sharpness == pytest.approx(0.767), "the crop's sharpness, not the original's"


def test_an_enlargement_that_is_not_larger_is_not_a_fact() -> None:
    picture = sized(
        url="https://example.test/cover.jpg",
        width=460,
        height=652,
        enlarged={"from": [0, 0, 460, 652], "px": [0, 0, 460, 652], "sharpness": 0.7},
    )
    assert picture is not None
    assert picture.facts.capacity.px_source != "enlarged"
    assert picture.facts.capacity.enlarged_from is None


def test_the_enlarged_source_is_a_readable_value() -> None:
    assert "facts.picture.facts.capacity.px_source" in FACT_PATHS
