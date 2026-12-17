"""The bounded passes that run after a decode: the picture's subject, its cut-out, its enlargement.

A decode already holds the bytes, so the passes that need them run here and nowhere else. Each is a
measured fact with its own per-run budget, so a morning's ingest spends seconds of CPU on them
rather than a minute: the subject (8 a run, ~100 ms), the cut-out (a matting model: 1.5 s for drawn
art, 6-8 s and ~11 GB for a photograph, so 4-8 a run by the row), and the enlargement (2 a run,
~1 s — four was killed at 1.5 GB of memory on a whole-day run, measured 2026-12-01). They live
apart from `picture_sizes` because they are not about sizes: they are the facts that need the
decoded bytes and a model.

`DecodePasses` is the one object a run threads through those passes: the subject's allowance and
the cut-out's, made where the run is made (`services/ingest.py`) so a run states what it spent.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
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
        # One slice measures its pictures in threads, so an admitted pass is counted under a lock.
        self._lock = threading.Lock()

    def admit_enlargement(self) -> bool:
        """Whether this run may spend one enlargement (a poster candidate costs ~1 s)."""
        with self._lock:
            if self.enlarged >= self._max_enlarged:
                return False
            self.enlarged += 1
            return True

    def admit(self) -> bool:
        """Whether this run may spend one subject pass."""
        with self._lock:
            if self.reads >= self._max:
                return False
            self.reads += 1
            return True

    def stats(self) -> dict[str, int]:
        return {"subjects": self.reads, "enlarged": self.enlarged}


class MatteBudget:
    """One run's allowance of cut-outs: a count per row, and the run's own seconds ceiling.

    Two ceilings, both rows: a row states how many pictures of its kind one run may cut
    (`max_per_run`: 4 for a photograph at ~11 GB, 8 for drawn art at ~2 GB) and the tools file
    states what the run may spend in wall-clock seconds. An admission is spent on the attempt, not
    on the success: a model that fails still cost its seconds, and a budget that forgets that is
    not a budget. A repeat costs nothing (the digest cache answers before the budget is asked).
    """

    def __init__(self, max_seconds: float | None = None, max_per_row: int | None = None) -> None:
        from app.core.matte import tools

        self._max_seconds = tools().max_seconds if max_seconds is None else max(0.0, max_seconds)
        # A caller that already narrowed the set to what a page prints states its own ceiling: the
        # rows' caps are an ingest run's (one source's leads), not a printed night's (a plan's set).
        self._cap = max_per_row
        self._per_row: dict[str, int] = {}
        self.seconds = 0.0
        self.made = 0
        self.refused = 0
        self._lock = threading.Lock()

    def admit(self, row: Any) -> bool:
        """Whether this run may spend one matte pass of this row's model."""
        cap = row.max_per_run if self._cap is None else max(0, self._cap)
        with self._lock:
            if self.seconds >= self._max_seconds or self._per_row.get(row.model, 0) >= cap:
                self.refused += 1
                return False
            self._per_row[row.model] = self._per_row.get(row.model, 0) + 1
            return True

    def spend(self, seconds: float, *, made: bool = True) -> None:
        """Record what one pass cost: a picture that failed still spent its time."""
        with self._lock:
            self.seconds += max(0.0, float(seconds))
            self.made += 1 if made else 0

    def stats(self) -> dict[str, Any]:
        return {
            "cut-outs": self.made,
            "seconds": round(self.seconds, 1),
            "refused": self.refused,
            "per_model": dict(self._per_row),
        }


@dataclass
class DecodePasses:
    """One run's allowance of the model passes a decode may spend: the subject and the cut-out.

    `owed_cutouts` is the printed night's rule (D237): a picture a page prints is re-read until it
    states a cut-out or the reason it has none, even when every other measurement is already there.
    Ingest leaves it off: a measured picture is measured once, and the cut-out pass rides on that
    decode or waits for the night that prints it.
    """

    subject: SubjectBudget = field(default_factory=SubjectBudget)
    matte: MatteBudget = field(default_factory=MatteBudget)
    owed_cutouts: bool = False
    #: Whether this run may spend the matting model at all. A slice that does not owes the
    #: cut-out still: `owes_cutout` keeps it a question until a run that spends one answers it.
    cutouts: bool = True
    #: Whether this run may spend the upscaler on a poster candidate.
    enlarge: bool = True

    def owes_cutout(self, picture: dict[str, Any], *, lead: bool = True) -> bool:
        """Whether this picture still owes a cut-out offer or a stated reason for having none."""
        if not self.owed_cutouts:
            return False
        if not lead:
            from app.core.matte import tools

            if tools().lead_only:
                return False
        facts = picture.get("picture_facts")
        if not isinstance(facts, dict):
            return True
        # A dumped record states both keys; "no answer yet" is a null value, not a missing key.
        return facts.get("cutout") is None and facts.get("cutout_absent") is None


def cheap_passes(limit: int = MAX_SUBJECTS_PER_RUN) -> DecodePasses:
    """The passes a reader's first edition pays: the facts a page needs to print and crop.

    The decode, the measure (with the text detector) and the subject mask — the numbers a page
    reads to place, shape and crop a picture. It spends neither the matting cut-out (a poster
    treatment's clip: 7 s and 13.6 GB a photograph, measured) nor the upscaler (a plate's need):
    measured on the 16-source pool, 31.1 s of 37.7 s of the picture stage for four leads the page
    never printed. A picture whose cut-out is not measured states nothing about it, so a pass that
    spends the matting model (`owed_cutouts`) still owes it the answer.

    `subject` reads every picture of the slice it was made for: the owed slice is already the
    ceiling, so the five-pass cap the eager ingest needed would drop the second half of it.
    """
    return DecodePasses(
        subject=SubjectBudget(max_reads=max(0, limit), max_enlarged=0),
        matte=MatteBudget(max_per_row=0),
        cutouts=False,
        enlarge=False,
    )


def background_passes(limit: int = MAX_SUBJECTS_PER_RUN) -> DecodePasses:
    """The passes the background pass pays, off the reader's path: the full set, slice-bounded.

    A scheduled ingest feeds the debt and no reader is waiting, so the cut-out and the enlargement
    the first edition skips are measured here, for the slice's own pictures (the subject cap is the
    slice, not the eager ingest's five).
    """
    return DecodePasses(subject=SubjectBudget(max_reads=max(0, limit)))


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


def _matte_payload(
    matte: Any, model: str, digest: str, *, source: str, content: str
) -> dict[str, Any]:
    """One measured cut-out as the fact family spells it: the offer, the subject, and its origin.

    The subject is stated from the matte's own full-resolution alpha, so the crop rules read a
    better box through the record they already have (`source: subject.mask.matte`). `source` and
    `content` are the address and the sha256 of the bytes the model read: the record a serving
    route re-derives the plate's own name from (ADR-0125), written here because this is the pass
    that held the bytes.
    """
    from app.core.matte import FACTS_VERSION

    return {
        "provenance": {
            "model": model,
            "facts_version": FACTS_VERSION,
            "content_digest": content,
            "sources": [source] if source else [],
        },
        "cutout": {
            "url": f"/cutouts/{digest}.webp",
            "model": model,
            "kind": matte.cut,
            "px_w": matte.px_w,
            "px_h": matte.px_h,
            "holds_px": matte.holds_px,
        },
        "subject": {
            "box": list(matte.box),
            "coverage": matte.coverage,
            "mask": matte.mask,
            "figures": [
                {"box": list(figure.box), "coverage": figure.coverage} for figure in matte.figures
            ],
            "count": len(matte.figures),
            "source": "subject.mask.matte",
        },
        "ramp_px": matte.ramp_px,
        "holds_px": matte.holds_px,
        "px": [matte.px_w, matte.px_h],
    }


def _state_cutout(
    picture: dict[str, Any], body: bytes, passes: DecodePasses | None, *, lead: bool = True
) -> None:
    """State the picture's cut-out, or why it has none: the offer the page negotiates with.

    The tools row picks the model by the material's kind (`core.matte.choice`), the run's budget
    bounds what it spends, and the digest makes a repeat free. A picture that cannot win a cut-out
    states the closed reason and no offer, so a colophon can print the difference between "too
    small to win one" and "this machine has no model".
    """
    from app.core import matte as matting
    from app.services.cutout_store import CutoutStore

    if passes is None or not body:
        return
    facts = picture.get("picture_facts")
    capacity = facts.get("capacity") if isinstance(facts, dict) else None
    if not isinstance(capacity, dict):
        return
    width = capacity.get("px_w")
    if not isinstance(width, int) or width <= 0:
        return
    shape = capacity.get("shape")
    if isinstance(shape, dict) and shape.get("card"):
        # A title card is a ground with lettering on it: there is no figure to cut out, and the
        # rule that says so is the measured card fact, not a second copy of it.
        _state_absence(picture, "not_eligible")
        return
    settings = matting.tools()
    url = picture.get("url")
    row, why = matting.choice(
        url=url if isinstance(url, str) else None,
        picture_kind=picture.get("kind") if isinstance(picture.get("kind"), str) else None,
        width=width,
        peak_mb=settings.peak_mb,
        lead=lead,
    )
    if row is None:
        _state_absence(picture, why or "not_eligible")
        return
    if not passes.cutouts:
        # The run does not spend the matting model: nothing stated, so the picture still owes a
        # cut-out answer to a pass that does (D237).
        return
    key = matting.digest(row.model, body)
    store = CutoutStore.at()
    stored = store.read(key)
    if stored is None:
        if not passes.matte.admit(row):
            _state_absence(picture, "over_budget")
            return
        measured = matting.matte_of(row, body)
        if measured is None:
            passes.matte.spend(0.0, made=False)
            _state_absence(picture, "no_subject")
            return
        passes.matte.spend(measured.seconds)
        fact = _matte_payload(
            measured,
            row.model,
            key,
            source=url if isinstance(url, str) else "",
            content=matting.content_digest(body),
        )
        store.write(key, measured.plate, fact)
    else:
        _plate, fact = stored
        fact = _provenance_on_hit(
            store, key, fact, body, url if isinstance(url, str) else "", row.model
        )
        if fact is None:
            # A plate whose sidecar does not recompute to its own name is not served: the page
            # prints the picture uncut and states the reason, rather than a mask nobody can vouch
            # for (ADR-0125 decision 2). The plate stays for a later pass to repair.
            _state_absence(picture, "provenance_inconsistent")
            return
    _state_offer(picture, fact)


def _provenance_on_hit(
    store: Any,
    digest: str,
    fact: dict[str, Any],
    body: bytes,
    url: str,
    model: str,
) -> dict[str, Any] | None:
    """Verify a stored plate's record against the bytes in hand, and backfill one if it has none.

    A cache hit used to leave an old sidecar untouched, so a plate measured before ADR-0125 could
    never be served. Here the pass always holds the body: it recomputes the plate's own name from
    the model and the content hash, and
    - a **missing** record is written (the bytes prove the key, and the URL is verified against
      them), so old plates become servable without re-running a model;
    - a **valid** record gains this URL only when the content hash is the body's AND the record
      recomputes to the plate's name — two legitimate addresses share one plate and neither revokes
      the other;
    - an **inconsistent** record (wrong model, wrong content hash, a name that does not recompute)
      returns `None` and the caller states `provenance_inconsistent`: fail closed, never repair.
    """
    from app.core.matte import FACTS_VERSION, content_digest
    from app.core.matte import digest as key_of
    from app.services.cutout_store import Provenance, provenance

    content = content_digest(body)
    if key_of(model, body) != digest:
        return None  # the body in hand is not the body this plate was cut from
    stated = provenance(fact)
    if stated is None:
        record = Provenance(
            model=model,
            facts_version=FACTS_VERSION,
            content_digest=content,
            sources=(url,) if url else (),
        )
        updated = {**fact, "provenance": record.as_fact()}
        store.write_sidecar(digest, updated)
        return updated
    if stated.content_digest != content or not stated.states(digest) or stated.model != model:
        return None
    if not url or url in stated.sources:
        return fact
    widened = Provenance(
        model=stated.model,
        facts_version=stated.facts_version,
        content_digest=stated.content_digest,
        sources=(*stated.sources, url),
    )
    updated = {**fact, "provenance": widened.as_fact()}
    store.write_sidecar(digest, updated)
    return updated


def _state_offer(picture: dict[str, Any], fact: dict[str, Any]) -> None:
    """Write one measured cut-out where the page reads it, its subject where the crop does."""
    offer = fact.get("cutout")
    subject = fact.get("subject")
    if not isinstance(offer, dict):
        return
    _forget(picture, "cutout_absent")
    _place(picture, "cutout", offer, in_capacity=False)
    if isinstance(subject, dict):
        _place(picture, "subject", subject)


def _state_absence(picture: dict[str, Any], why: str) -> None:
    """State why this picture offers no cut-out, and never beside an offer."""
    _forget(picture, "cutout")
    _place(picture, "cutout_absent", why, in_capacity=False)


def _forget(picture: dict[str, Any], fact: str) -> None:
    """Drop one stated fact from the record that owns facts, so a re-run states one answer."""
    _record_of(picture).pop(fact, None)


def _record_of(picture: dict[str, Any]) -> dict[str, Any]:
    """The dict that owns this payload's facts: the record when it states one, else the payload.

    A payload that carries the whole record (`picture_facts`) is read from that record alone: a
    flat key beside it is shadowed, which is how the subject pass left no readable subject on
    every decoded picture (measured 0 of 10 445, BRIEF-FX3 §2).
    """
    facts = picture.get("picture_facts")
    return facts if isinstance(facts, dict) else picture


def _place(picture: dict[str, Any], fact: str, value: Any, *, in_capacity: bool = True) -> None:
    """State one measured fact where `facts.pictures.sized` reads it, and only there.

    A capacity fact (`subject`, `baked_text`) goes inside the record's capacity; a family fact
    (`cutout`, `cutout_absent`) is the record's own key. The flat key is written only for a payload
    older than the record, which is the payload shape a decode wrote before it existed.
    """
    facts = picture.get("picture_facts")
    if not in_capacity:
        if isinstance(facts, dict):
            facts[fact] = value
        else:
            picture[fact] = value
        return
    capacity = facts.get("capacity") if isinstance(facts, dict) else None
    if isinstance(capacity, dict):
        capacity[fact] = value
        return
    picture[fact] = value
