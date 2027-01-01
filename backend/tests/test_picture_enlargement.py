"""F3: the decoded enlargement fact reaches the plan with its identity and the writer's sidecar."""

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from app.core import upscale
from app.curated.contracts.facts import Entry
from app.curated.facts.pictures import lead_picture, sized


def test_the_dead_enlarge_budget_is_deleted() -> None:
    assert not hasattr(upscale, "EnlargeBudget")
    from app.services.picture_budgets import SubjectBudget

    budget = SubjectBudget(max_enlarged=2)
    assert budget.admit_enlargement() is True
    assert budget.admit_enlargement() is True
    assert budget.admit_enlargement() is False
    assert upscale.MAX_ENLARGED_PER_RUN == 2


def test_decoded_facts_keep_the_sibling_enlargement_and_the_plan_names_it() -> None:
    """The decoded path keeps the enlargement fact, and the drawn plan carries its identity."""
    stored_facts = {
        "capacity": {"px_w": 460, "px_h": 652, "sharpness": 0.5, "contrast": 0.5},
        "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
        "content_hash": "a" * 64,
    }
    enlarged = {
        "from": [0, 0, 460, 652],
        "px": [0, 0, 1840, 2608],
        "sharpness": 0.41,
        "model": "realesr-general-x4v3",
        "transform": "enlarge-v3",
        "source_digest": "a" * 64,
        "artifact_digest": "b" * 64,
    }
    picture = sized(
        url="https://s4.anilist.co/file/x.jpg",
        width=460,
        height=652,
        sharpness=0.5,
        contrast=0.5,
        picture_facts=stored_facts,
        enlarged=enlarged,
    )
    assert picture is not None
    capacity = picture.facts.capacity
    assert (
        capacity.px_w,
        capacity.px_h,
        capacity.px_source,
        capacity.enlarged_from,
        capacity.sharpness,
    ) == (1840, 2608, "enlarged", (460, 652), 0.41)
    record = picture.facts.enlargement
    assert record is not None
    assert record.model == "realesr-general-x4v3"
    assert record.transform == "enlarge-v3"
    assert record.source_digest == "a" * 64
    assert record.artifact_digest == "b" * 64

    from app.curated.flow.form_primitives import _picture

    primitive = _picture(
        Entry(entry_id="e1"),
        picture,
        x=0,
        y=0,
        w=460,
        h=652,
        role="picture",
        slot="lead",
        franchise="",
        group="g",
    )
    scale = primitive.picture_scale
    assert scale is not None
    assert scale.native_px == (1840, 2608)
    assert scale.px_source == "enlarged"
    assert scale.enlarged_from == (460, 652)
    assert scale.enlarged_model == "realesr-general-x4v3"
    assert scale.enlarged_sharpness == 0.41
    assert scale.enlarged_transform == "enlarge-v3"
    assert scale.source_digest == "a" * 64
    assert scale.artifact_digest == "b" * 64
    reasons = [one for one in scale.reasons if one.code == "art.picture.enlarged"]
    assert len(reasons) == 1
    assert reasons[0].code == "art.picture.enlarged"
    assert reasons[0].kind == "art"
    assert reasons[0].params == {
        "from": "460x652",
        "to": "1840x2608",
        "model": "realesr-general-x4v3",
        "sharpness": 0.41,
    }


def test_the_enlargement_pass_stores_plate_identity_and_folds_it_into_stored_facts(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The writer names the source, transform and artifact, and the stored fact keeps them."""
    from app.services.derived_pictures import Store
    from app.services.picture_budgets import SubjectBudget
    from app.services.picture_passes import _state_enlargement

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    larger = b"larger plate bytes"

    class Quality:
        sharpness = 0.41

    monkeypatch.setattr(upscale, "available", lambda: True)
    monkeypatch.setattr(upscale, "should_enlarge", lambda _w, _h: True)
    monkeypatch.setattr(upscale, "enlarge", lambda _body: larger)
    monkeypatch.setattr(upscale, "crop_of", lambda _body, _box: (b"crop", (0, 0, 1840, 2608)))
    import app.core.picture_quality as quality_module

    monkeypatch.setattr(quality_module, "measure", lambda _body: Quality())
    picture: dict[str, Any] = {
        "url": "https://example.test/cover.jpg",
        "width": 460,
        "height": 652,
        "picture_facts": {
            "capacity": {"px_w": 460, "px_h": 652, "sharpness": 0.5, "contrast": 0.5},
            "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
        },
    }
    source = b"the source cover bytes"
    source_digest = hashlib.sha256(source).hexdigest()
    _state_enlargement(picture, source, SubjectBudget(max_enlarged=1), width=460, height=652)

    plate = Store.at().record(source_digest, "enlarge-v3")
    assert plate is not None and plate.body == larger
    enlarged = picture["enlarged"]
    assert (enlarged["from"], enlarged["px"], enlarged["sharpness"]) == (
        [0, 0, 460, 652],
        [0, 0, 1840, 2608],
        0.41,
    )
    assert enlarged["model"] == "realesr-general-x4v3"
    assert enlarged["transform"] == "enlarge-v3"
    assert enlarged["source_digest"] == source_digest
    assert enlarged["artifact_digest"] == plate.artifact_digest
    facts = picture["picture_facts"]
    assert facts["capacity"]["px_w"] == 1840 and facts["capacity"]["px_h"] == 2608
    assert facts["capacity"]["px_source"] == "enlarged"
    assert facts["capacity"]["enlarged_from"] == [460, 652]
    assert facts["capacity"]["sharpness"] == 0.41
    record = facts["enlargement"]
    assert record["transform"] == "enlarge-v3"
    assert record["artifact_digest"] == plate.artifact_digest
    assert record["source_digest"] == source_digest
    decoded = lead_picture({"image": picture})
    assert decoded is not None
    assert (decoded.facts.capacity.px_w, decoded.facts.capacity.px_h) == (1840, 2608)
    assert decoded.facts.enlargement is not None
    assert decoded.facts.enlargement.artifact_digest == plate.artifact_digest
