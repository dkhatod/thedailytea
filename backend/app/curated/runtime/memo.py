"""Per-request memo for the curated composer: content keys and the measured-pure caches.

One `MeasureMemo` lives for one compose request (the frames of one issue and the settle
inside each). The measured-pure caches (`fit_brief`, block `render`, the band form's
`_rendered`) and the identity-keyed compose cache share that lifetime: a cache dies with
the request, so no cache outlives the paper it measured and no mutable global grows across
requests in a long-lived worker.

**The stores are bounded.** One `BoundedStore` owns each measured store's entries, weights and
running byte total: render/band stores evict by estimated retained bytes
(`MAX_MEASURED_BYTES`), composed papers by count and estimated bytes
(`MAX_COMPOSED`, `MAX_COMPOSED_BYTES`), More back pages by count and estimated bytes
(`MAX_MORE`, `MAX_MORE_BYTES`), and briefs by entry count (`MAX_MEASURED`). An entry
over budget is refused after dropping any stale value for its key.

**The keys are exact.** A wrong key silently changes the page, so each key carries every
input its function reads. Two helpers, the style's cut tables and a facts mapping's picture
provenance, reuse one answer per object identity inside the request (MAX_REUSED each) and
hold the object in the entry so an id cannot be recycled while its answer lives:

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
MAX_COMPOSED = 2
MAX_COMPOSED_BYTES = 16 * 1024 * 1024
COMPOSED_BYTES_BASE = 300_000
PAGE_BYTES = 2_000
PRIMITIVE_BYTES = 3_500
MAX_MEASURED = 50_000
MAX_MEASURED_BYTES = 16 * 1024 * 1024
MAX_MORE = 1
MAX_MORE_BYTES = 8 * 1024 * 1024
MAX_REUSED = 2
ENTRY_BYTES = 1_024
PART_BYTES = 3_200
LINE_BYTES = 440


def entry_bytes(parts: Sequence[Any]) -> int:
    total = ENTRY_BYTES
    for part in parts:
        total += PART_BYTES
        for line in getattr(part, "lines", ()):
            total += LINE_BYTES + len(getattr(line, "text", ""))
    return total


def answer_bytes(answer: Any) -> int:
    parts = getattr(answer, "parts", None)
    if parts is not None:
        return entry_bytes(parts)
    if isinstance(answer, str):
        return ENTRY_BYTES + len(answer)
    return ENTRY_BYTES


def composed_bytes(paper: Any) -> int:
    pages = getattr(paper, "pages", None)
    if not isinstance(pages, Sequence) or isinstance(pages, (str, bytes)):
        return COMPOSED_BYTES_BASE
    primitives = sum(len(getattr(page, "primitives", ())) for page in pages)
    return COMPOSED_BYTES_BASE + len(pages) * PAGE_BYTES + primitives * PRIMITIVE_BYTES


def pages_bytes(pages: Sequence[Any]) -> int:
    primitives = sum(len(getattr(page, "primitives", ())) for page in pages)
    return ENTRY_BYTES + len(pages) * PAGE_BYTES + primitives * PRIMITIVE_BYTES


class BoundedStore:
    """One measured LRU store: its entries, their byte weights and the running byte total."""

    def __init__(self) -> None:
        self.entries: OrderedDict[Any, Any] = OrderedDict()
        self._weights: dict[Any, int] = {}
        self.bytes = 0

    def remember(
        self,
        key: Any,
        entry: Any,
        weight: int,
        *,
        max_bytes: int,
        max_count: int | None = None,
    ) -> None:
        """Store the entry within both budgets; an oversize value drops any stale key."""
        self._drop(key)
        if weight > max_bytes:
            return
        self.entries[key] = entry
        self._weights[key] = weight
        self.bytes += weight
        while self.entries and (
            self.bytes > max_bytes or (max_count is not None and len(self.entries) > max_count)
        ):
            old, _ = self.entries.popitem(last=False)
            self.bytes -= self._weights.pop(old, 0)

    def _drop(self, key: Any) -> None:
        if key in self.entries:
            del self.entries[key]
            self.bytes -= self._weights.pop(key, 0)


class MeasureMemo:
    """The one request's caches and identity digests (see the module docstring)."""

    def __init__(self) -> None:
        self.briefs: OrderedDict[tuple[Any, ...], tuple[Any, ...]] = OrderedDict()
        self._digests: dict[int, tuple[object, str]] = {}
        self._facts_digests: dict[int, tuple[object, str]] = {}
        self._candidate_keys: dict[int, tuple[object, str]] = {}
        self._identities: dict[tuple[Any, ...], tuple[object, str]] = {}
        self._reused: dict[str, OrderedDict[int, tuple[object, Any]]] = {}
        self._stores = {
            "render": BoundedStore(),
            "band": BoundedStore(),
            "compose": BoundedStore(),
            "more": BoundedStore(),
        }
        self.hits = {
            "brief": 0,
            "render": 0,
            "band": 0,
            "compose": 0,
            "more": 0,
            "cuts": 0,
            "provenance": 0,
        }
        self.misses = {
            "brief": 0,
            "render": 0,
            "band": 0,
            "compose": 0,
            "more": 0,
            "cuts": 0,
            "provenance": 0,
        }

    # ---- identity digests (canonical content, computed once per object) ------
    def digest(self, obj: Any) -> str:
        """The canonical sha256 of a frozen contract model (its own sorted JSON)."""
        key = id(obj)
        hit = self._digests.get(key)
        if hit is not None and hit[0] is obj:
            return hit[1]
        if hasattr(obj, "model_dump_json"):
            text = obj.model_dump_json()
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

    def reuse(self, slot: str, obj: Any, build: Callable[[], Any]) -> Any:
        """One request-scoped answer per object identity, bounded per slot by MAX_REUSED.

        The entry holds the object itself, so a hit proves the same frozen input and an id
        cannot be recycled while its answer lives. A store never outlives the request.
        """
        store = self._reused.setdefault(slot, OrderedDict())
        key = id(obj)
        hit = store.get(key)
        if hit is not None and hit[0] is obj:
            store.move_to_end(key)
            self.hits[slot] += 1
            return hit[1]
        value = build()
        store[key] = (obj, value)
        store.move_to_end(key)
        while len(store) > MAX_REUSED:
            store.popitem(last=False)
        self.misses[slot] += 1
        return value

    # ---- bounded stores ------------------------------------------------------
    @property
    def renders(self) -> OrderedDict[Any, Any]:
        return self._stores["render"].entries

    @property
    def bands(self) -> OrderedDict[Any, Any]:
        return self._stores["band"].entries

    @property
    def composed(self) -> OrderedDict[Any, Any]:
        return self._stores["compose"].entries

    @property
    def more(self) -> OrderedDict[Any, Any]:
        return self._stores["more"].entries

    @property
    def render_bytes(self) -> int:
        return self._stores["render"].bytes

    @property
    def band_bytes(self) -> int:
        return self._stores["band"].bytes

    @property
    def compose_bytes(self) -> int:
        return self._stores["compose"].bytes

    def remember_compose(self, key: str, paper: Any) -> None:
        self._stores["compose"].remember(
            key,
            paper,
            composed_bytes(paper),
            max_bytes=MAX_COMPOSED_BYTES,
            max_count=MAX_COMPOSED,
        )

    def remember_more(self, key: Any, entry: Any, weight: int) -> None:
        self._stores["more"].remember(
            key, entry, weight, max_bytes=MAX_MORE_BYTES, max_count=MAX_MORE
        )

    def remember_render(self, key: Any, entry: Any, weight: int) -> None:
        self._stores["render"].remember(key, entry, weight, max_bytes=MAX_MEASURED_BYTES)

    def remember_band(self, key: Any, entry: Any, weight: int) -> None:
        self._stores["band"].remember(key, entry, weight, max_bytes=MAX_MEASURED_BYTES)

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
        id(type_scale),
    )
    hit = memo.bands.get(key)
    if (
        hit is not None
        and hit[0] is style
        and hit[1] is cuts
        and hit[2] is facts
        and hit[3] is type_scale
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
    memo.remember_band(key, (style, cuts, facts, type_scale, shape, answer), answer_bytes(answer))
    return answer
