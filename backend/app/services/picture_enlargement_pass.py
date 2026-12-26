"""The enlargement pass: store the upscale plate with its identity and state the fact."""

from __future__ import annotations

import hashlib
from typing import Any

from app.services.picture_budgets import SubjectBudget


def _subject_box_of(picture: dict[str, Any]) -> tuple[float, float, float, float] | None:
    """The crop a poster prints: the subject's union box when one was measured, else the frame."""
    subject = picture.get("subject")
    if isinstance(subject, dict) and isinstance(subject.get("box"), list | tuple):
        box = tuple(float(value) for value in subject["box"])
        if len(box) == 4:
            return (box[0], box[1], box[2], box[3])
    return None


def _state_enlargement(
    picture: dict[str, Any],
    body: bytes,
    subjects: SubjectBudget | None,
    *,
    width: int,
    height: int,
    model: str = "realesr-general-x4v3",
) -> None:
    """Enlarge a poster candidate when the run may, and state its identity and measured fact.

    The rule is the page's, not the model's: only a picture smaller than the plate it would fill and
    at least the smallest rung is a candidate; the budget is `MAX_ENLARGED_PER_RUN` a run. An
    enlargement never turns a soft frame sharp, so the sharpness is measured after it, on the crop,
    and the page still has to earn the size it now states.
    """
    from app.core import upscale
    from app.core.picture_quality import measure

    if subjects is None or not upscale.available():
        return
    if not upscale.should_enlarge(width, height):
        return
    if not subjects.admit_enlargement():
        return
    larger = upscale.enlarge(body)
    if larger is None:
        return
    cropped = upscale.crop_of(larger, _subject_box_of(picture))
    if cropped is None:
        return
    crop, _ = cropped
    quality = measure(crop)
    if quality is None:
        return
    big_width, big_height = (
        round(width * upscale.SCALE),
        round(height * upscale.SCALE),
    )
    transform = "enlarge-v3"
    source_digest = hashlib.sha256(body).hexdigest()
    stored = None
    if isinstance(picture.get("url"), str):
        from app.services.derived_pictures import Store

        try:
            store = Store.at()
            try:
                stored = store.store(
                    source_digest,
                    transform,
                    larger,
                    fact={
                        "model": model,
                        "from": [0, 0, width, height],
                        "px": [0, 0, big_width, big_height],
                        "sharpness": round(quality.sharpness, 3),
                    },
                )
            except FileExistsError:
                stored = store.record(source_digest, transform)
        except (OSError, ValueError):
            stored = None
    if stored is None:
        return
    fact = stored.fact
    stored_px = fact.get("px", [0, 0, big_width, big_height])
    big_width, big_height = int(stored_px[2]), int(stored_px[3])
    sharpness = fact.get("sharpness", round(quality.sharpness, 3))
    model_name = fact.get("model") if isinstance(fact.get("model"), str) else model
    picture["enlarged"] = {
        "from": [0, 0, width, height],
        "px": [0, 0, big_width, big_height],
        "sharpness": sharpness,
        "model": model_name,
        "transform": transform,
        "source_digest": source_digest,
        "artifact_digest": stored.artifact_digest,
        "derived": stored.path.name,
    }
    facts = picture.get("picture_facts")
    if isinstance(facts, dict):
        capacity = facts.get("capacity")
        if isinstance(capacity, dict):
            capacity.update(
                {
                    "px_w": big_width,
                    "px_h": big_height,
                    "px_source": "enlarged",
                    "enlarged_from": [width, height],
                    "sharpness": sharpness,
                }
            )
        facts["enlargement"] = {
            "transform": transform,
            "model": model_name,
            "from_px": [width, height],
            "px": [big_width, big_height],
            "sharpness": sharpness,
            "source_digest": source_digest,
            "artifact_digest": stored.artifact_digest,
        }


__all__ = ["_state_enlargement"]
