"""The shared picture fixture states each scene fact only when the test states it."""

from __future__ import annotations

from app.curated.flow.beat import scene_quality
from tests.curated_picture_fixtures import drawn_picture


def _facts(**kwargs):
    return drawn_picture(url="https://example.test/scene.jpg", aspect="3:2", **kwargs).facts


def test_unstated_scene_facts_stay_absent() -> None:
    facts = _facts()
    assert facts.affordance.measured is True
    assert facts.affordance.usable_work_art is True
    assert facts.capacity.px_w and facts.capacity.px_h
    assert facts.capacity.quiet_region is None
    assert facts.capacity.baked_text == ()
    assert facts.capacity.subject is None
    assert facts.palette is None
    assert facts.content_hash is None


def test_each_scene_fact_is_independently_expressible() -> None:
    quiet = _facts(quiet_region={"share": 0.6, "box": [0.0, 0.0, 1.0, 0.4]})
    assert quiet.capacity.quiet_region is not None
    assert quiet.capacity.baked_text == () and quiet.palette is None
    assert quiet.capacity.subject is None and quiet.content_hash is None

    lettered = _facts(lettering=[[0.1, 0.1, 0.9, 0.3]])
    assert len(lettered.capacity.baked_text) == 1
    assert lettered.capacity.quiet_region is None and lettered.palette is None

    palette = _facts(
        palette={"night": "#0b0d12", "accent": "#c9a227", "ink": "#f4f1e8", "chroma": 0.4}
    )
    assert palette.palette is not None and palette.palette.night == "#0b0d12"
    assert palette.capacity.quiet_region is None and palette.capacity.subject is None

    subject = _facts(subject={"box": [0.2, 0.2, 0.6, 0.8], "source": "subject.mask.u2netp"})
    assert subject.capacity.subject is not None
    assert subject.capacity.subject.box == (0.2, 0.2, 0.6, 0.8)
    assert subject.palette is None and subject.content_hash is None

    hashed = _facts(content_hash="cafe" * 16)
    assert hashed.content_hash == "cafe" * 16
    assert hashed.palette is None and hashed.capacity.subject is None


def test_unmeasured_is_an_expressible_negative() -> None:
    facts = _facts(measured=False)
    assert facts.affordance.measured is False
    assert facts.affordance.usable_work_art is False
    assert facts.capacity.quiet_region is None
    assert facts.capacity.baked_text == ()
    assert facts.capacity.subject is None
    assert facts.palette is None
    assert facts.content_hash is None
    assert scene_quality(facts) == 0.0
