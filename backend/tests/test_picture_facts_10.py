"""The baked-text measure: a local detector finds the type drawn into the pixels.

The poster and the still crops must keep clear of burned-in lettering (`docs/picture-facts.md` §7),
and set 9's hand measure found a caption strip but missed a title drawn on busy art. This module's
falsifiers are the ones that measure failed: a title on busy art must be found, a photograph must
state nothing, and the fact contract's cap must hold (8 boxes, `contracts/picture_facts.py`).

The model is PP-OCR's DB detector (mobile `ch_PP-OCRv4`, Apache-2.0) through onnxruntime on the CPU:
~15 ms a picture, 4.7 MB, loaded once per process. A deployment without the model or its runtime
states no lettering and never raises, the way the subject mask states no subject.
"""

from __future__ import annotations

import random
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.core import text_detect
from app.core.picture_quality import measure
from app.core.text_detect import MAX_BOXES, available, boxes_of


def png(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def glyphs(image: Image.Image, words: str, at: tuple[int, int], size: int = 44) -> None:
    """A real line of words, with a real face: the measure reads lettering, not bars."""
    ImageDraw.Draw(image).text(
        at, words, font=ImageFont.load_default(size=size), fill=(252, 252, 250)
    )


def banner() -> Image.Image:
    """A flat banner with one line of words across it."""
    image = Image.new("RGB", (480, 270), (28, 34, 52))
    glyphs(image, "DARK MACHINE", (30, 104))
    return image


def busy_art(title: bool) -> Image.Image:
    """Key art: hundreds of coloured shapes, the way a cover is drawn, with or without a title."""
    generator = random.Random(11)  # noqa: S311 - a synthetic frame, not a secret
    image = Image.new("RGB", (460, 641), (16, 18, 34))
    draw = ImageDraw.Draw(image)
    for _ in range(3000):
        x = generator.randrange(460)
        y = generator.randrange(641)
        size = generator.randint(4, 44)
        draw.ellipse(
            (x, y, x + size, y + size),
            fill=(
                generator.randrange(30, 210),
                generator.randrange(30, 210),
                generator.randrange(90, 255),
            ),
        )
    if title:
        glyphs(image, "DARK MACHINE", (14, 300), size=52)
    return image


def photograph_like() -> Image.Image:
    """A ground with grain and a soft shape: no lettering anywhere."""
    generator = random.Random(3)  # noqa: S311 - a synthetic frame, not a secret
    image = Image.new("RGB", (480, 270))
    draw = ImageDraw.Draw(image)
    for x in range(480):
        shade = 40 + x * 180 // 480
        draw.line((x, 0, x, 270), fill=(shade, shade, shade))
    draw.ellipse((140, 60, 340, 240), fill=(150, 150, 150))
    pixels = image.load()
    for _ in range(30000):
        x = generator.randrange(480)
        y = generator.randrange(270)
        red, green, blue = pixels[x, y]  # type: ignore[index]
        grain = generator.randint(-25, 25)
        pixels[x, y] = (  # type: ignore[index]
            max(0, min(255, red + grain)),
            max(0, min(255, green + grain)),
            max(0, min(255, blue + grain)),
        )
    return image


pytestmark = pytest.mark.skipif(
    not available(), reason="the text model or its runtime is not installed"
)


def test_a_line_of_words_states_one_box_over_it() -> None:
    quality = measure(png(banner()))
    assert quality is not None
    assert quality.baked_text, "the drawn line of words states a box"
    x0, y0, x1, y1 = quality.baked_text[0]
    assert x0 < 0.10 and x1 > 0.65, "the box spans the words"
    assert 0.30 < y0 < 0.46 and 0.44 < y1 < 0.60, "the box sits on the line's band"


def test_a_title_drawn_on_busy_art_is_found() -> None:
    """Set 9's named miss: a title over hundreds of shapes read as no lettering at all."""
    with_title = measure(png(busy_art(title=True)))
    without = measure(png(busy_art(title=False)))
    assert without is not None and with_title is not None
    assert with_title.baked_text, "the title drawn over busy art is stated"
    assert without.baked_text == (), "the same art with no title states nothing"
    boxes = with_title.baked_text
    assert max(box[2] - box[0] for box in boxes) > 0.5, "a box covers most of the title's width"


def test_a_photograph_like_ground_states_no_box() -> None:
    quality = measure(png(photograph_like()))
    assert quality is not None
    assert quality.baked_text == ()


def test_the_fact_contract_cap_holds() -> None:
    """A page of separate lines states at most `MAX_BOXES`, the contract's own limit."""
    image = Image.new("RGB", (600, 900), (24, 24, 28))
    for row in range(12):
        glyphs(image, "LINE", (40, 20 + row * 70), size=32)
    boxes = boxes_of(image)
    assert 0 < len(boxes) <= MAX_BOXES


def test_boxes_are_shares_of_the_frame_in_reading_order() -> None:
    boxes = boxes_of(busy_art(title=True))
    assert boxes
    for x0, y0, x1, y1 in boxes:
        assert 0.0 <= x0 < x1 <= 1.0
        assert 0.0 <= y0 < y1 <= 1.0
    assert [box[1] for box in boxes] == sorted(box[1] for box in boxes), "top to bottom"


def test_a_wide_banner_is_read() -> None:
    """A 1900x400 banner: the shape AniList states, where a title is one long line."""
    image = Image.new("RGB", (1900, 400), (12, 14, 20))
    glyphs(image, "FOOL NIGHT", (120, 160), size=64)
    boxes = boxes_of(image)
    assert boxes, "the banner's words are found"
    assert boxes[0][2] - boxes[0][0] > 0.2


def test_a_deployment_without_the_model_states_no_lettering(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(text_detect, "MODEL", Path("/nonexistent/ppocr-v4-det.onnx"))
    assert text_detect.available() is False
    assert text_detect.boxes_of(banner()) == ()


def test_the_model_loads_once_for_the_process() -> None:
    assert text_detect._session() is text_detect._session()
