"""The poster facts on a payload that was decoded before the facts existed (BRIEF-FX3).

A decode states the whole pixel record once, and `facts.pictures.sized` reads that record and
nothing beside it. The subject pass and the lettering measure landed after 201 pictures were
decoded, so the pass has to state its two facts *where a reader reads them*: into the record when
the payload carries one, beside it when it does not. Without that placement the subject pass was
invisible — 0 of 10 445 stored pictures stated a subject (EXIT-FX2 §4).
"""

from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.core.picture_text import text_boxes
from app.core.subject_mask import available as subject_available
from app.core.text_detect import available as text_available
from app.curated.contracts.picture_facts import PictureCapacity, facts_for
from app.curated.facts.pictures import lead_picture
from app.services.picture_passes import SubjectBudget, _state_subject, state_poster_facts


def _record() -> dict[str, Any]:
    """One whole facts record, as a decode states it: the shape `sized` reads alone."""
    capacity = PictureCapacity(px_w=460, px_h=652, px_source="decoded")
    facts = facts_for(url="https://example.test/lead.jpg", capacity=capacity, measured=True)
    return facts.model_dump(mode="json")


def _measured_payload() -> dict[str, Any]:
    """One picture as a decode leaves it: the whole record, and no subject yet."""
    return {
        "url": "https://example.test/lead.jpg",
        "width": 460,
        "height": 652,
        "picture_facts": _record(),
    }


def _bare_payload() -> dict[str, Any]:
    """One picture as an older decode leaves it: flat numbers, and no record."""
    return {"url": "https://example.test/lead.jpg", "width": 460, "height": 652, "sharpness": 0.4}


@pytest.mark.skipif(not subject_available(), reason="the subject model is not here")
def test_a_subject_pass_reaches_the_reader_of_a_decoded_picture() -> None:
    """The subject the pass states is the subject the page reads.

    A payload with a facts record carries its measurements there; `sized` reads that record and
    ignores a flat key beside it, so a fact written flat is a fact no page can see.
    """
    payload = _measured_payload()
    _state_subject(payload, _disc(), _AlwaysAdmits())
    picture = lead_picture({"image": payload})
    assert picture is not None
    subject = picture.facts.capacity.subject
    assert subject is not None
    assert subject.source == "subject.mask.u2netp"


@pytest.mark.skipif(not subject_available(), reason="the subject model is not here")
def test_a_subject_pass_still_reaches_an_older_payload() -> None:
    payload = _bare_payload()
    _state_subject(payload, _disc(), _AlwaysAdmits())
    picture = lead_picture({"image": payload})
    assert picture is not None
    assert picture.facts.capacity.subject is not None


@pytest.mark.skipif(not text_available(), reason="the text model or its runtime is not here")
def test_a_stated_title_reaches_the_reader_of_a_decoded_picture() -> None:
    """A drawn title over a still ground is stated where the page reads it."""
    payload = _measured_payload()
    stated = state_poster_facts(payload, _title_card())
    assert stated is True
    picture = lead_picture({"image": payload})
    assert picture is not None
    assert picture.facts.capacity.baked_text, "the lettering must reach the capacity"


@pytest.mark.skipif(not text_available(), reason="the text model or its runtime is not here")
def test_lettering_found_nowhere_is_stated_as_measured_and_not_as_absent() -> None:
    """The measure ran and found nothing: the key says so, and a reader can tell it apart."""
    payload = _measured_payload()
    stated = state_poster_facts(payload, _blank())
    assert stated is True
    capacity = payload["picture_facts"]["capacity"]
    assert "baked_text" in capacity, "'measured, nothing found' is not 'nobody looked'"
    assert capacity["baked_text"] == []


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


def _title_card() -> bytes:
    """A card: real words drawn across a still ground, the shape a feed prints for a still."""
    image = Image.new("RGB", (640, 360), (20, 22, 30))
    ImageDraw.Draw(image).text(
        (70, 140), "DARK MACHINE", font=ImageFont.load_default(size=72), fill=(250, 248, 240)
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _blank() -> bytes:
    image = Image.new("RGB", (320, 200), (200, 200, 198))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class _AlwaysAdmits(SubjectBudget):
    """The budget, spent: this test measures placement, not an allowance."""

    def __init__(self) -> None:
        super().__init__(max_reads=0)

    def admit(self) -> bool:
        return True


def test_the_text_measure_on_a_card_states_boxes() -> None:
    """The fixture states lettering at all, so the test above can be about placement."""
    image = Image.open(io.BytesIO(_title_card())).convert("RGB")
    assert text_boxes(image)
