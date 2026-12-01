"""The bounded passes that run after a decode: the picture's subject, and its enlargement.

A decode already holds the bytes, so the two passes that need them run here and nowhere else. Each
is a measured fact with its own per-run budget, so a morning's ingest spends a second of CPU on them
rather than a minute: the subject (8 a run, ~100 ms) and the enlargement (2 a run, ~1 s — four was
killed at 1.5 GB of memory on a whole-day run, measured 2026-12-01). They live apart from
`picture_sizes` because they are not about sizes: they are the facts that need the decoded bytes and
a model.
"""

from __future__ import annotations

from typing import Any

from app.core.upscale import MAX_ENLARGED_PER_RUN as MAX_ENLARGED_PER_RUN

#: How many pictures one run may cost a subject pass. The model is 100 ms a picture on this machine,
#: so the ceiling is a small fixed slice of a run, not a share of it. A picture past it states no
#: subject: the slot is nullable, and a poster falls back to its maskless layout.
MAX_SUBJECTS_PER_RUN = 8


class SubjectBudget:
    """One run's allowance of subject passes, counted so a run can say what it did not read."""

    def __init__(self, max_reads: int = MAX_SUBJECTS_PER_RUN, max_enlarged: int = 4) -> None:
        self._max = max(0, max_reads)
        self.reads = 0
        self._max_enlarged = max(0, max_enlarged)
        self.enlarged = 0

    def admit_enlargement(self) -> bool:
        """Whether this run may spend one enlargement (a poster candidate costs ~1 s)."""
        if self.enlarged >= self._max_enlarged:
            return False
        self.enlarged += 1
        return True

    def admit(self) -> bool:
        """Whether this run may spend one subject pass."""
        if self.reads >= self._max:
            return False
        self.reads += 1
        return True

    def stats(self) -> dict[str, int]:
        return {"subjects": self.reads, "enlarged": self.enlarged}


def _state_enlargement(
    picture: dict[str, Any],
    body: bytes,
    subjects: SubjectBudget | None,
    *,
    width: int,
    height: int,
    model: str = "realesr-general-x4v3",
) -> None:
    """Enlarge a poster candidate when the run may, and state the size, the from-size and the
    sharpness measured on the crop the poster prints.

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
    from app.services.derived_pictures import Store

    transform = "enlarge-anime6b" if model == "anime6b" else "enlarge-v3"
    stored = None
    if isinstance(picture.get("url"), str):
        try:
            stored = Store.at().store(str(picture["url"]), transform, larger, replace=True)
        except (OSError, ValueError):
            stored = None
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
    picture["enlarged"] = {
        "from": [0, 0, width, height],
        "px": [0, 0, big_width, big_height],
        "sharpness": round(quality.sharpness, 3),
        "model": model,
        "derived": stored.name if stored is not None else None,
    }


def _subject_box_of(picture: dict[str, Any]) -> tuple[float, float, float, float] | None:
    """The crop a poster prints: the subject's union box when one was measured, else the frame."""
    subject = picture.get("subject")
    if isinstance(subject, dict) and isinstance(subject.get("box"), list | tuple):
        box = tuple(float(value) for value in subject["box"])
        if len(box) == 4:
            return (box[0], box[1], box[2], box[3])
    return None


def _state_subject(picture: dict[str, Any], body: bytes, subjects: SubjectBudget | None) -> None:
    """State the picture's subject, when the run may spend one pass and the model is here.

    The fact goes where a reader reads it (`_place`): a page reads one fact family, and the
    mask, the box and the coverage arrive as the record's own `subject`.
    """
    from app.core.subject_mask import available, subject_of

    if subjects is None or not available() or not subjects.admit():
        return
    subject = subject_of(body)
    if subject is None:
        return
    _place(picture, "subject", _subject_payload(subject))


def state_poster_facts(picture: dict[str, Any], body: bytes) -> bool:
    """State what is *in* the picture — its figure and its burned-in lettering — on a payload.

    A payload decoded before these two facts existed states the pixels and neither fact, and a
    decode is the licensed path to the bytes: this is the same measure the decode runs, for the
    payloads that already have their other numbers (`core/subject_mask`, `core/picture_text`,
    BRIEF-FX3 §2). It writes nothing it did not measure: a frame the model reads as no figure
    states no subject, and the lettering is stated even when it is empty, so a reader can tell
    "measured, nothing burned in" from "nobody looked".

    Returns whether anything was stated, so a caller can say what it spent.
    """
    from app.core.picture_text import boxes_in
    from app.core.subject_mask import available, subject_of
    from app.core.text_detect import available as text_available

    stated = False
    if text_available():
        # An empty tuple is a measurement here, not a silence: the key's presence is the record
        # that the detector ran on this file.
        _place(picture, "baked_text", [list(box) for box in boxes_in(body)])
        stated = True
    if available():
        subject = subject_of(body)
        if subject is not None:
            _place(picture, "subject", _subject_payload(subject))
            stated = True
    return stated


def _subject_payload(subject: Any) -> dict[str, Any]:
    """One measured subject as the payload spells it: the box, the coverage, the mask."""
    return {
        "box": list(subject.box),
        "coverage": subject.coverage,
        "mask": subject.mask,
        "figures": [
            {"box": list(figure.box), "coverage": figure.coverage} for figure in subject.figures
        ],
        "count": len(subject.figures),
        "source": "subject.mask.u2netp",
    }


def _place(picture: dict[str, Any], fact: str, value: Any) -> None:
    """State one measured fact where `facts.pictures.sized` reads it, and only there.

    A payload that carries the whole record (`picture_facts`) is read from that record alone: a
    flat key beside it is shadowed, which is how the subject pass left no readable subject on
    every decoded picture (measured 0 of 10 445, BRIEF-FX3 §2). So the record is written when the
    payload states one with a capacity, and the flat key when the payload is older than the record.
    """
    facts = picture.get("picture_facts")
    capacity = facts.get("capacity") if isinstance(facts, dict) else None
    if isinstance(capacity, dict):
        capacity[fact] = value
        return
    picture[fact] = value
