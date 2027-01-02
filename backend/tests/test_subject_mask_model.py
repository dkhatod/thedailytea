"""The subject model's own answers: box, coverage, mask and two figures on one ground."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image, ImageDraw

from app.core.subject_mask import MIN_COVERAGE, available, subject_of
from app.curated.contracts.picture_mask import MASK_COLUMNS

pytestmark = pytest.mark.heavy


def _disc(width: int = 460, height: int = 652, radius: int = 120) -> bytes:
    """A figure on a ground: a light disc, centred, on a dark field."""
    image = Image.new("RGB", (width, height), (18, 22, 30))
    draw = ImageDraw.Draw(image)
    draw.ellipse(
        (width // 2 - radius, height // 2 - radius, width // 2 + radius, height // 2 + radius),
        fill=(235, 228, 216),
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.skipif(not available(), reason="the subject model or its runtime is not installed")
def test_a_figure_on_a_ground_states_its_box_and_coverage() -> None:
    subject = subject_of(_disc())
    assert subject is not None
    x0, y0, x1, y1 = subject.box
    assert 0.15 < x0 < 0.35 and 0.65 < x1 < 0.85
    assert 0.25 < y0 < 0.45 and 0.55 < y1 < 0.75
    assert 0.08 < subject.coverage < 0.25
    assert subject.coverage >= MIN_COVERAGE


@pytest.mark.skipif(not available(), reason="the subject model or its runtime is not installed")
def test_the_mask_is_small_and_readable() -> None:
    subject = subject_of(_disc())
    assert subject is not None
    raw = base64.b64decode(subject.mask, validate=True)
    with Image.open(io.BytesIO(raw)) as mask:
        assert mask.width == MASK_COLUMNS
        assert mask.height >= MASK_COLUMNS, "a portrait keeps its rows"
    assert len(subject.mask) < 4096, "a mask is a shape to draw behind, not a cut-out"


def _two_figures(width: int = 460, height: int = 652) -> bytes:
    """Two figures on one ground: the cover the model answers one subject for."""
    image = Image.new("RGB", (width, height), (18, 22, 30))
    draw = ImageDraw.Draw(image)
    draw.ellipse((width // 5 - 90, 200, width // 5 + 90, 520), fill=(235, 228, 216))
    draw.ellipse((4 * width // 5 - 80, 260, 4 * width // 5 + 80, 540), fill=(220, 200, 190))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.mark.skipif(not available(), reason="the subject model or its runtime is not installed")
def test_two_figures_are_two_boxes_and_a_union() -> None:
    subject = subject_of(_two_figures())
    assert subject is not None
    assert len(subject.figures) >= 2, "a mask with two blobs states two figures"
    ordered = sorted(subject.figures, key=lambda figure: figure.box[0])
    left, right = ordered[0], ordered[-1]
    assert left.box[2] < right.box[0], "the boxes do not overlap: they are two figures"
    union = subject.box
    assert union[0] <= left.box[0] and union[2] >= right.box[2], "the union holds both"
    assert subject.coverage >= left.coverage + right.coverage - 0.01
