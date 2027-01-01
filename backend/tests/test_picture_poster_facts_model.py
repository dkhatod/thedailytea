"""The subject pass's placement on payloads with and without a decoded facts record."""

from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image, ImageDraw

from app.core.subject_mask import available as subject_available
from app.curated.contracts.picture_facts import PictureCapacity, facts_for
from app.curated.facts.pictures import lead_picture
from app.services.picture_passes import SubjectBudget, _state_subject

pytestmark = pytest.mark.heavy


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


class _AlwaysAdmits(SubjectBudget):
    """The budget, spent: this test measures placement, not an allowance."""

    def __init__(self) -> None:
        super().__init__(max_reads=0)

    def admit(self) -> bool:
        return True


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
