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

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.services.supplied_cutout import SuppliedCutout

from app.services.picture_budgets import (
    MAX_ENLARGED_PER_RUN as MAX_ENLARGED_PER_RUN,
)
from app.services.picture_budgets import (
    MAX_SUBJECTS_PER_RUN as MAX_SUBJECTS_PER_RUN,
)
from app.services.picture_budgets import (
    MatteBudget as MatteBudget,
)
from app.services.picture_budgets import (
    SubjectBudget as SubjectBudget,
)
from app.services.picture_enlargement_pass import (
    _state_enlargement as _state_enlargement,
)


@dataclass
class DecodePasses:
    """One run's allowance of the model passes a decode may spend: the subject and the cut-out.

    `owed_cutouts` is the printed night's rule (D237): a picture a page prints is re-read until it
    states a cut-out or the reason it has none, even when every other measurement is already there.
    Ingest leaves it off: a measured picture is measured once, and the cut-out pass rides on that
    decode or waits for the night that prints it. Supplied pack-pinned alpha assets travel here
    and bypass the model rows, so no model is spent or required for them.
    """

    subject: SubjectBudget = field(default_factory=SubjectBudget)
    matte: MatteBudget = field(default_factory=MatteBudget)
    owed_cutouts: bool = False
    #: Whether this run may spend the matting model at all. A slice that does not owes the
    #: cut-out still: `owes_cutout` keeps it a question until a run that spends one answers it.
    cutouts: bool = True
    #: Whether this run may spend the upscaler on a poster candidate.
    enlarge: bool = True
    supplied: tuple[SuppliedCutout, ...] = ()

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
    if passes.supplied:
        from app.services.supplied_cutout import apply_supplied_cutout

        outcome = apply_supplied_cutout(picture, body, passes.supplied)
        if outcome is not None:
            if outcome.fact is not None:
                _state_offer(picture, outcome.fact)
            else:
                _state_absence(picture, outcome.absent or "provenance_inconsistent")
            return
    facts = picture.get("picture_facts")
    existing = facts.get("cutout") if isinstance(facts, dict) else None
    if (
        isinstance(existing, dict)
        and existing.get("origin") == "supplied"
        and existing.get("source_digest") == matting.content_digest(body)
        and existing.get("source_digest") == (facts or {}).get("content_hash")
    ):
        return
    if not passes.cutouts:
        # why: the run spends no matting model, so it states no cut-out answer · D237
        # why: a pass that does spend the model must still find the cut-out owed · D237
        return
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
    key = matting.digest(row.model, body)
    store = CutoutStore.at()
    stored = store.read(key)
    if stored is None:
        from app.services.picture_admission import admit_peak
        from app.services.picture_owed_state import DEFER_SECONDS, OwedStateStore, cutout_params

        owed_key = url if isinstance(url, str) and url else key
        ledger = OwedStateStore.at()
        prior = ledger.read(owed_key, cutout_params(row.model))
        if prior is not None and not prior.may_attempt():
            # A deferred or failed key waits for its retry clock: the reason is already stated,
            # and a second attempt inside the clock would burn a run for the same answer.
            return
        gate = admit_peak(row.peak_mb)
        if not gate.admitted:
            # The machine lacks the headroom this row's stated `peak_mb` budgets (12,000 MB for
            # a photograph, measured 13.6 GB RSS): defer before the forward instead of being
            # OOM-killed. Nothing is stated about the picture, so the cut-out stays owed and
            # the reason is recorded on the attempt ledger with a retry clock.
            ledger.record_deferred(
                owed_key,
                cutout_params(row.model),
                gate.reason or {"kind": "picture", "code": "memory_headroom", "params": {}},
                retry_after=time.time() + DEFER_SECONDS,
            )
            return
        if not passes.matte.admit(row):
            _state_absence(picture, "over_budget")
            return
        attempt = matting.attempt_of(row, body)
        measured = attempt.matte
        if measured is None:
            passes.matte.spend(0.0, made=False)
            failure = (
                attempt.why
                if attempt.why in ("no_subject", "inference_failed", "model_absent")
                else "inference_failed"
            )
            OwedStateStore.at().record_failure(
                owed_key,
                cutout_params(row.model),
                {"kind": "picture", "code": failure, "params": {"model": row.model}},
            )
            _state_absence(picture, failure)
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
    from app.services.picture_owed_state import OwedStateStore, cutout_params

    OwedStateStore.at().record_success(
        url if isinstance(url, str) and url else key, cutout_params(row.model)
    )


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
