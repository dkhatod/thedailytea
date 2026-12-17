"""Per-request memo for the curated composer: content keys and the measured-pure caches.

One `MeasureMemo` lives for one compose request (the frames of one issue and the settle
inside each). The measured-pure caches (`fit_brief`, block `render`, the band form's
`_rendered`) and the identity-keyed compose cache share that lifetime: a cache dies with
the request, so no cache outlives the paper it measured and no mutable global grows across
requests in a long-lived worker.

**The keys are exact.** A wrong key silently changes the page, so each key carries every
input its function reads:

- a measure cache keys on the *identity* of the immutable objects it reads (style, cuts
  mapping, the item's `ItemFacts`, the frame's `TypeScale`) and holds strong references to
  them in the entry, so a hit proves the same objects — content cannot change under a frozen
  model and an id cannot be recycled while the entry lives;
- the compose cache keys on the **content** a compose reads: the style's canonical JSON
  digest, the facts' item-version set digest (every `ItemFacts`' own JSON digest), the cuts'
  metrics ids, the frame id, the scale step, `already_settled`, the printed cut ends, the
  goodbye words, and the candidate's canonical identity (plan, arrangements, templates,
  crowns, cover, treatments and the candidate's reasons). `test_curated_flow_memo.py` pins
  the key against every field `book._compose_at` reads: change either and the test reds.
"""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from typing import Any

#: Composed papers kept for an equal input inside one request: enough for the settle's
#: immediate retries and a frame's repeated trial, small enough to bound memory (a paper
#: plan is the largest object the composer holds).
MAX_COMPOSED = 8
#: Measured-pure entries kept per request before the oldest are dropped.
MAX_MEASURED = 50_000


class MeasureMemo:
    """The one request's caches and identity digests (see the module docstring)."""

    def __init__(self) -> None:
        self.briefs: OrderedDict[tuple[Any, ...], tuple[Any, ...]] = OrderedDict()
        self.renders: OrderedDict[tuple[Any, ...], tuple[Any, ...]] = OrderedDict()
        self.bands: OrderedDict[tuple[Any, ...], tuple[Any, ...]] = OrderedDict()
        self.composed: OrderedDict[str, Any] = OrderedDict()
        self.pours: OrderedDict[tuple[Any, ...], Any] = OrderedDict()
        self.slots: dict[tuple[int, str], tuple[object, frozenset[str]]] = {}
        self.scale_keys: dict[int, tuple[object, str]] = {}
        self.pour_objs: dict[int, tuple[object, Any]] = {}
        self._digests: dict[int, tuple[object, str]] = {}
        self._facts_digests: dict[int, tuple[object, str]] = {}
        self._candidate_keys: dict[int, tuple[object, str]] = {}
        self._identities: dict[tuple[Any, ...], tuple[object, str]] = {}
        self.hits = {"brief": 0, "render": 0, "band": 0, "compose": 0, "pour": 0}
        self.misses = {"brief": 0, "render": 0, "band": 0, "compose": 0, "pour": 0}

    # ---- identity digests (canonical content, computed once per object) ------
    def digest(self, obj: Any) -> str:
        """The canonical sha256 of a frozen contract model (its own sorted JSON)."""
        key = id(obj)
        hit = self._digests.get(key)
        if hit is not None and hit[0] is obj:
            return hit[1]
        if hasattr(obj, "model_dump_json"):
            text = obj.model_dump_json(warnings=False)
        else:
            text = json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)
        value = hashlib.sha256(text.encode("utf-8")).hexdigest()
        self._digests[key] = (obj, value)
        return value

    def facts_digest(self, facts: Mapping[str, Any]) -> str:
        """The item-version set and every item's own content: the facts a compose reads."""
        key = id(facts)
        hit = self._facts_digests.get(key)
        if hit is not None and hit[0] is facts:
            return hit[1]
        h = hashlib.sha256()
        for item_id in sorted(facts):
            one = facts[item_id]
            h.update(item_id.encode("utf-8"))
            h.update(b"\0")
            h.update(str(getattr(one, "version_id", "")).encode("utf-8"))
            h.update(b"\0")
            h.update(self.digest(one).encode("ascii"))
            h.update(b"\n")
        value = h.hexdigest()
        self._facts_digests[key] = (facts, value)
        return value

    def identity_for(self, candidate: Any) -> str:
        """`Candidate.identity()` once per distinct printed shape in this request.

        The identity is a sha256 over the editorial plan's canonical JSON and the candidate's
        axes; it is asked for several times per candidate (the allowance's cost ledger, the
        compose memo's key, the flatplan record's binding). The cache names every field the
        identity reads and holds the plan itself, so a hit is the same plan and same axes.
        """
        plan = candidate.plan
        cover_findings = tuple(
            sorted(
                json.dumps(one.model_dump(mode="json"), sort_keys=True)
                for one in candidate.reasons
                if one.code == "layout.cover_admissible"
            )
        )
        key = (
            id(plan),
            tuple(sorted(candidate.arrangements.items())),
            tuple(sorted(candidate.templates.items())),
            tuple(sorted(candidate.crowns.items())),
            candidate.cover,
            tuple(sorted(candidate.treatments.items())),
            cover_findings,
        )
        hit = self._identities.get(key)
        if hit is not None and hit[0] is plan:
            return hit[1]
        value = candidate.identity()
        self._identities[key] = (plan, value)
        return value

    def candidate_key(self, candidate: Any) -> str:
        """The candidate's printed-shape identity plus the reasons the compose carries."""
        key = id(candidate)
        hit = self._candidate_keys.get(key)
        if hit is not None and hit[0] is candidate:
            return hit[1]
        reasons = tuple(one.model_dump_json() for one in candidate.reasons)
        value = hashlib.sha256(
            (self.identity_for(candidate) + "\0" + "\0".join(reasons)).encode("utf-8")
        ).hexdigest()
        self._candidate_keys[key] = (candidate, value)
        return value

    # ---- bounded stores ------------------------------------------------------
    def remember_compose(self, key: str, paper: Any) -> None:
        self.composed[key] = paper
        self.composed.move_to_end(key)
        while len(self.composed) > MAX_COMPOSED:
            self.composed.popitem(last=False)

    @staticmethod
    def _bounded(store: OrderedDict[Any, Any]) -> None:
        """Keep a bounded store true LRU: drop the oldest entry, never clear the whole store."""
        while len(store) > MAX_MEASURED:  # pragma: no cover - a long issue only
            store.popitem(last=False)


_ACTIVE: ContextVar[MeasureMemo | None] = ContextVar("curated_measure_memo", default=None)


def active() -> MeasureMemo | None:
    """The request's memo, or None outside a compose (a caller measuring one block alone)."""
    return _ACTIVE.get()


@contextmanager
def use_memo() -> Iterator[MeasureMemo]:
    """The request's memo: the outer caller's when one is active, else a fresh one."""
    current = _ACTIVE.get()
    if current is not None:
        yield current
        return
    memo = MeasureMemo()
    token = _ACTIVE.set(memo)
    try:
        yield memo
    finally:
        _ACTIVE.reset(token)


def compose_key(
    memo: MeasureMemo,
    *,
    style: Any,
    facts: Mapping[str, Any],
    cuts: Mapping[str, Any],
    frame_id: str,
    step: float,
    already_settled: bool,
    cut_ends: Mapping[str, int] | None,
    goodbye: str,
    candidate: Any | None,
    plan: Any,
) -> str:
    """The canonical content identity of everything `book._compose_at` reads.

    A candidate carries its own printed shape (plan, arrangements, templates, crowns, cover,
    treatments) and its reasons; without one (a department-less edition) the plan and the
    empty axes are named directly.
    """
    if candidate is not None:
        choice = ["candidate", memo.candidate_key(candidate)]
    else:
        choice = ["plan", memo.digest(plan)]
    parts: Sequence[object] = [
        "compose-v1",
        memo.digest(style),
        memo.facts_digest(facts),
        tuple(sorted(str(one) for one in cuts)),
        frame_id,
        repr(float(step)),
        "settled" if already_settled else "walked",
        None if cut_ends is None else tuple(sorted((str(k), int(v)) for k, v in cut_ends.items())),
        goodbye,
        *choice,
    ]
    return hashlib.sha256(
        json.dumps(parts, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


def scoped[T](fn: Callable[..., T]) -> Callable[..., T]:
    """Run `fn` inside the request's memo, reusing an outer caller's when one is active."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> T:
        with use_memo():
            return fn(*args, **kwargs)

    return wrapper


#: Every field of a band form row `choose_band`/`_rendered` reads; a new row is one field here.
BAND_FORM_FIELDS = (
    "name",
    "min_share",
    "max_share",
    "preference",
    "columns",
    "brief_lines",
    "picture",
    "without_picture",
    "rows",
    "rows_brief_lines",
    "anchor",
)


def item_key(memo: MeasureMemo | None, item: Any) -> str | None:
    """The canonical content digest of an `ItemFacts`, or None for no item.

    A caller may build an equal copy of an item (a cut slice does); keying on object identity
    made every re-render of an unchanged body a miss. The digest is cached on the object.
    """
    if item is None:
        return None
    if memo is None:
        return hashlib.sha256(item.model_dump_json().encode()).hexdigest()
    return memo.digest(item)


def scale_key(memo: MeasureMemo, type_scale: Any) -> str:
    """The canonical content of a `TypeScale`: equal tables share one render cache key.

    A caller may build a fresh `TypeScale()` (or a frame's scaled copy) per call; keying on
    object identity made every such call a miss even though the table is the same. The
    default is the hot path and answers without serializing.
    """
    if type_scale is None:
        return "default"
    if (
        not getattr(type_scale, "roles", None)
        and type_scale.text == 1.0
        and type_scale.display == 1.0
    ):
        return "default"
    hit = memo.scale_keys.get(id(type_scale))
    if hit is not None and hit[0] is type_scale:
        return hit[1]
    value = type_scale.model_dump_json()
    memo.scale_keys[id(type_scale)] = (type_scale, value)
    return value


def band_answer(
    memo: MeasureMemo,
    compute: Any,
    style: Any,
    shape: Any,
    frame_id: str,
    cuts: Any,
    facts: Any,
    ids: Any,
    form: Any,
    story: str,
    width: int,
    type_scale: Any,
) -> Any:
    """One band form's rendered answer for a pool, memoised by the frozen inputs it reads."""
    key = (
        id(style),
        id(shape),
        frame_id,
        id(cuts),
        id(facts),
        tuple(ids),
        tuple(getattr(form, name) for name in BAND_FORM_FIELDS),
        story,
        width,
        scale_key(memo, type_scale),
    )
    hit = memo.bands.get(key)
    if (
        hit is not None
        and hit[0] is style
        and hit[1] is cuts
        and hit[2] is facts
        and hit[4] is shape
    ):
        memo.bands.move_to_end(key)
        memo.hits["band"] += 1
        return hit[5]
    answer = compute(
        style,
        shape,
        frame_id,
        cuts,
        facts,
        ids,
        form=form,
        story=story,
        width=width,
        type_scale=type_scale,
    )
    memo.misses["band"] += 1
    memo.bands[key] = (style, cuts, facts, type_scale, shape, answer)
    memo._bounded(memo.bands)
    return answer
