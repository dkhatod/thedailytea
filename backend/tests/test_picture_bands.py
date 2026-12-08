"""The frame inside the file: bars measured, the true aspect taken from them, and a caption band.

A source hands us a file whose edges are not the picture's. YouTube serves a vertical Short inside a
16:9 frame (its 9:16 content in the middle, a blurred copy either side); a broadcast clip arrives
letterboxed; burned-in captions sit at the foot of the content. Each is measured on the decode, so a
crop and an aspect come from facts and never from the file's own edges.
"""

from __future__ import annotations

import io
from random import Random

from PIL import Image, ImageDraw, ImageFilter

from app.core.picture_quality import _bands, measure
from app.curated.contracts.form_route import FACT_PATHS
from app.curated.contracts.picture_facts import PictureCapacity, _frame_size, shape_of
from app.curated.facts.pictures import sized


def _noise(width: int, height: int, *, seed: int = 7) -> Image.Image:
    """A frame with detail everywhere: a photograph, for this measure's purpose."""
    rng = Random(seed)  # noqa: S311 - a synthetic frame, not a secret
    image = Image.new("RGB", (width, height))
    image.putdata([(rng.randrange(60, 200),) * 3 for _ in range(width * height)])
    return image


def _short(width: int = 640, height: int = 360) -> Image.Image:
    """A vertical frame in the middle, a blurred copy of it either side: what YouTube serves."""
    centre = _noise(int(width * 0.32), height, seed=11)
    frame = Image.new("RGB", (width, height), (20, 20, 20))
    blurred = centre.filter(ImageFilter.GaussianBlur(8)).resize((width, height))
    frame.paste(blurred, (0, 0))
    left = (width - centre.width) // 2
    frame.paste(centre, (left, 0))
    return frame


def _letterboxed(width: int = 480, height: int = 480, bar: int = 70) -> Image.Image:
    frame = Image.new("RGB", (width, height), (0, 0, 0))
    frame.paste(_noise(width, height - 2 * bar), (0, bar))
    return frame


def _captioned(width: int = 480, height: int = 480) -> Image.Image:
    """A frame of quiet detail with a band of lettering in its lower third."""
    image = Image.new("RGB", (width, height), (60, 60, 60))
    draw = ImageDraw.Draw(image)
    # A band of strokes: every other row of a text block carries lettering's horizontal marks,
    # which is what a row profile sees (a single outline row is a false band).
    for row in range(320, 392, 2):
        draw.rectangle((40, row, 40 + 360, row), fill=(255, 255, 255))
    return image


def _bands_of(image: Image.Image) -> tuple[object, object, object, object]:
    return _bands(image)


def test_a_pillarboxed_short_states_the_frame_it_really_is() -> None:
    frame, bars, _caption, _top = _bands_of(_short())
    assert bars == "pillar"
    assert frame is not None
    assert isinstance(frame, tuple)
    x0, y0, x1, y1 = frame
    assert 0.25 < x0 < 0.40 and 0.60 < x1 < 0.75, "the content sits in the middle third"
    assert y0 == 0.0 and y1 == 1.0, "a pillarboxed frame is full height"


def test_a_blurred_bar_that_keeps_a_gradient_is_still_a_bar() -> None:
    """A lit room blurred keeps a tone gradient (std 17 on the Veritasium tape short)."""
    short = _short()
    ramp = Image.linear_gradient("L").resize((640, 360)).point(lambda v: 70 + v * 60 // 255)
    sides = Image.merge("RGB", (ramp, ramp, ramp))
    left = (640 - int(640 * 0.32)) // 2
    sides.paste(short.crop((left, 0, 640 - left, 360)), (left, 0))
    frame, bars, _caption, _top = _bands_of(sides)
    assert bars == "pillar" and frame is not None


def test_a_letterboxed_clip_states_its_bands() -> None:
    frame, bars, _caption, _top = _bands_of(_letterboxed())
    assert bars == "letter"
    assert frame is not None
    assert isinstance(frame, tuple)
    _x0, y0, _x1, y1 = frame
    assert 0.0 < y0 < 0.25 and 0.75 < y1 < 1.0


def test_a_photograph_states_no_frame_and_no_bars() -> None:
    assert _bands_of(_noise(480, 320)) == (None, None, None, None)


def test_burned_in_captions_are_found_at_the_foot_of_the_frame() -> None:
    _frame, _bars, caption, top = _bands_of(_captioned())
    assert isinstance(caption, float) and isinstance(top, float)
    assert 0.02 <= caption <= 0.4
    assert 0.6 <= top < 1.0, "the band's top edge is in the frame's bottom half"


def test_a_bar_is_flat_not_merely_quiet() -> None:
    """A vignette over art is quiet and varies: it is not a bar (measured on a 7680x5120 plate)."""
    from random import Random

    rng = Random(3)  # noqa: S311 - a synthetic frame, not a secret
    base = _noise(480, 320, seed=5).filter(ImageFilter.GaussianBlur(1))
    paint = ImageDraw.Draw(base)
    for row in range(320):
        for column in range(480):
            if column < 90 or column > 390:
                tone = rng.randrange(60, 190)
                paint.point((column, row), fill=(tone, tone, tone))
    _frame, bars, _caption, _top = _bands_of(base)
    assert bars is None, "a quiet margin that varies is art, not a pillarbox"


def test_a_quiet_picture_has_no_caption_band() -> None:
    _frame, _bars, caption, top = _bands_of(_noise(480, 320))
    assert caption is None and top is None


def test_the_shape_comes_from_the_frame_not_the_files_edges() -> None:
    """A 16:9 file holding a 9:16 short is a portrait picture: that is the page's shape."""
    capacity = PictureCapacity(px_w=1280, px_h=720, frame=(0.342, 0.0, 0.658, 1.0))
    shape = shape_of(capacity)
    assert shape.band == "portrait"
    assert shape.aspect is not None and 0.5 < shape.aspect < 0.6
    assert _frame_size(capacity) == (404, 720), "the content's own pixels, not the file's"


def test_a_frame_box_that_is_not_a_rectangle_is_refused() -> None:
    capacity = PictureCapacity(px_w=100, px_h=100, frame=(0.6, 0.0, 0.4, 1.0))
    assert _frame_size(capacity) == (100, 100), "a broken box falls back to the file's own size"
    picture = sized(url="https://example.test/x.jpg", frame=(0.6, 0.0, 0.4, 1.0))
    assert picture is not None
    assert picture.facts.capacity.frame is None


def test_a_measured_frame_reaches_the_facts_from_the_payload() -> None:
    picture = sized(
        url="https://example.test/short.jpg",
        width=1280,
        height=720,
        frame=(0.342, 0.0, 0.658, 1.0),
        bars="pillar",
        caption=0.024,
    )
    assert picture is not None
    capacity = picture.facts.capacity
    assert capacity.frame == (0.342, 0.0, 0.658, 1.0)
    assert capacity.bars == "pillar"
    assert capacity.caption == 0.024
    assert shape_of(capacity).band == "portrait"
    assert sized(url="https://example.test/x.jpg", bars="none") is not None


def test_the_decode_states_the_three_new_facts() -> None:
    buffer = io.BytesIO()
    _short().save(buffer, format="JPEG", quality=92)
    quality = measure(buffer.getvalue())
    assert quality is not None
    assert quality.bars == "pillar"
    assert quality.frame is not None
    assert (quality.px_w, quality.px_h) == (640, 360)


def test_the_three_facts_are_readable_by_a_form_row() -> None:
    for path in (
        "facts.picture.facts.capacity.frame",
        "facts.picture.facts.capacity.bars",
        "facts.picture.facts.capacity.caption",
    ):
        assert path in FACT_PATHS
