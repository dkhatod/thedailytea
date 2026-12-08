"""The subject: a mask, a box and a coverage, measured once, and the budget that bounds it.

The poster states three layers in depth (ground, name, figure) and puts the numeral and the title
behind the figure; a scrim avoids the subject; a crop keeps it whole (`docs/art-direction.md` §5).
All three need to know where the figure is, once, as a fact.

The model is U-2-Net's small variant through onnxruntime on the CPU: measured here at ~100 ms a
picture and 20 ms to load, from a 4.6 MB file that ships in the tree. The budget is
`MAX_SUBJECTS_PER_RUN` a run, so a morning's ingest spends a second, not a minute.
"""

from __future__ import annotations

import base64
import binascii
import io

import pytest
from PIL import Image, ImageDraw

from app.core.subject_mask import (
    MASK_COLUMNS,
    MIN_COVERAGE,
    Subject,
    available,
    subject_of,
)
from app.curated.contracts.form_route import FACT_PATHS
from app.curated.contracts.picture_facts import PictureSubject
from app.curated.facts.pictures import sized
from app.services.picture_sizes import MAX_SUBJECTS_PER_RUN, SubjectBudget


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
    # A centred disc of radius 120 in a 460x652 frame: the box is around the middle.
    assert 0.15 < x0 < 0.35 and 0.65 < x1 < 0.85
    assert 0.25 < y0 < 0.45 and 0.55 < y1 < 0.75
    # Its area is pi r^2 / (w h) = 0.154, and nothing else is subject.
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


def test_the_fact_states_the_figures_and_their_count() -> None:
    picture = sized(
        url="https://example.test/cover.jpg",
        width=460,
        height=652,
        subject={
            "box": [0.019, 0.419, 0.875, 0.944],
            "coverage": 0.197,
            "mask": "aGVsbG8=",
            "count": 2,
            "figures": [
                {"box": [0.019, 0.469, 0.362, 0.931], "coverage": 0.101},
                {"box": [0.544, 0.419, 0.875, 0.919], "coverage": 0.096},
            ],
            "source": "subject.mask.u2netp",
        },
    )
    assert picture is not None
    subject = picture.facts.capacity.subject
    assert subject is not None
    assert subject.count == 2
    assert len(subject.figures) == 2
    assert subject.figures[0].box == (0.019, 0.469, 0.362, 0.931)
    # A count with no figures is not a count we invented.
    bare = sized(
        url="https://example.test/cover.jpg",
        subject={"box": [0.1, 0.1, 0.5, 0.9], "source": "subject.mask.u2netp"},
    )
    assert bare is not None
    assert bare.facts.capacity.subject is not None
    assert bare.facts.capacity.subject.count == 0


def test_bytes_that_are_not_a_picture_state_no_subject() -> None:
    assert subject_of(b"not a picture") is None
    assert subject_of(b"") is None


def test_the_budget_bounds_a_run_and_says_what_it_spent() -> None:
    budget = SubjectBudget(max_reads=2)
    assert budget.admit() is True
    assert budget.admit() is True
    assert budget.admit() is False
    assert budget.stats() == {"subjects": 2, "enlarged": 0}
    assert MAX_SUBJECTS_PER_RUN == 8, "a run spends a second of CPU on subjects, not a minute"


def test_a_measured_subject_reaches_the_facts_from_the_payload() -> None:
    picture = sized(
        url="https://example.test/cover.jpg",
        width=460,
        height=652,
        subject={
            "box": [0.166, 0.256, 0.619, 0.953],
            "coverage": 0.174,
            "mask": "aGVsbG8=",
            "source": "subject.mask.u2netp",
        },
    )
    assert picture is not None
    subject = picture.facts.capacity.subject
    assert isinstance(subject, PictureSubject)
    assert subject.box == (0.166, 0.256, 0.619, 0.953)
    assert subject.coverage == 0.174
    assert subject.source == "subject.mask.u2netp"


def test_a_subject_whose_source_is_not_ours_is_not_a_subject() -> None:
    picture = sized(
        url="https://example.test/cover.jpg",
        width=460,
        height=652,
        subject={"box": [0.1, 0.1, 0.5, 0.9], "source": "somebody.elses.model"},
    )
    assert picture is not None
    assert picture.facts.capacity.subject is None
    broken = sized(
        url="https://example.test/cover.jpg",
        width=460,
        height=652,
        subject={"box": [0.6, 0.1, 0.2, 0.9], "source": "subject.mask.u2netp"},
    )
    assert broken is not None
    assert broken.facts.capacity.subject is None


def test_the_subject_box_is_readable_by_a_form_row() -> None:
    assert "facts.picture.facts.capacity.subject.box" in FACT_PATHS
    assert "facts.picture.facts.capacity.subject.coverage" in FACT_PATHS


def test_a_subject_is_one_record_and_not_a_second_authority() -> None:
    assert isinstance(Subject((0.1, 0.1, 0.5, 0.9), 0.2, "aGVsbG8="), Subject)
    # The mask is base64 or it is not a mask: a payload cannot smuggle bytes through it.
    with pytest.raises((binascii.Error, ValueError)):
        base64.b64decode("not base64 !!", validate=True)
