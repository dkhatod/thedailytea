from __future__ import annotations

from app.curated.contracts.page_draw import ClipRow
from app.curated.contracts.picture_facts import PictureSubject, facts_for
from app.curated.flow.draw import clip_of
from app.curated.styles import load_style

from .curated_editor_fixtures import facts, picture_of


def _picture_with_mask(mask: str = "AAAA"):
    picture = picture_of(facts("i1", picture=True))
    measured = facts_for(url=picture.url)
    subject = PictureSubject(box=(0.1, 0.1, 0.9, 0.9), source="subject.mask.u2netp", mask=mask)
    capacity = measured.capacity.model_copy(update={"subject": subject})
    return picture.model_copy(update={"facts": measured.model_copy(update={"capacity": capacity})})


def test_a_requested_cutout_with_no_offer_states_clip_unavailable() -> None:
    style = load_style()
    picture = _picture_with_mask()

    clip, reason = clip_of(ClipRow(by="cutout"), picture, 640, style)

    assert clip is None
    assert reason is not None
    assert reason.code == "clip.unavailable"
    assert reason.kind == "layout"
    assert reason.params == {"by": "cutout", "cause": "missing_offer", "need_px": 640}


def test_a_requested_mask_with_no_subject_mask_states_clip_unavailable() -> None:
    style = load_style()
    picture = picture_of(facts("i1", picture=True))

    clip, reason = clip_of(ClipRow(by="mask"), picture, 400, style)

    assert clip is None
    assert reason is not None
    assert reason.code == "clip.unavailable"
    assert reason.kind == "layout"
    assert reason.params == {"by": "mask", "cause": "missing_offer", "need_px": 400}


def test_a_requested_cutout_with_no_picture_states_the_missing_picture_cause() -> None:
    style = load_style()

    clip, reason = clip_of(ClipRow(by="cutout"), None, 300, style)

    assert clip is None
    assert reason is not None
    assert reason.code == "clip.unavailable"
    assert reason.params == {"by": "cutout", "cause": "missing_picture", "need_px": 300}
