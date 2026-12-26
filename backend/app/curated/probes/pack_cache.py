"""Process-local content-keyed memo for fixture pack compositions.

Pack previews and their tests compose the same fixture edition several times: the frozen pack
proof freezes every old edition before and after an upgrade, and the front door previews the
same pack from more than one test. The composer is pure, so identical inputs may share one
result; the key carries the whole style, editorial plan, ordered facts, resolved frames and
close, and every hit returns a deep copy so a caller can mutate its own paper without reaching
the cache or a neighbour. Refusals are never stored, and a call that hands in observable state
(variants, on_stage, executor) bypasses the memo entirely.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections import OrderedDict
from collections.abc import Mapping, Sequence

from app.compose_families import OnStage
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import PlanVariant
from app.curated.runtime.fanout import Executor
from app.services.curated_compose import CuratedPlans, compose_plans

MAX_ENTRIES = 24
_MEMO: OrderedDict[str, CuratedPlans] = OrderedDict()


def compose_key(
    *,
    style: Style,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frames: Sequence[str] = (),
    goodbye: str = "",
) -> str:
    """The content key of one fixture composition, independent of identity and call order."""
    resolved = tuple(frames) or tuple(frame.frame_id for frame in style.frames)
    digest = hashlib.sha256()
    digest.update(b"pack-cache-v1\x00")
    digest.update(style.model_dump_json().encode())
    digest.update(b"\x00")
    digest.update(editorial.model_dump_json().encode())
    digest.update(b"\x00")
    ordered_facts = [[key, facts[key].model_dump(mode="json")] for key in facts]
    digest.update(json.dumps(ordered_facts, sort_keys=True, separators=(",", ":")).encode())
    digest.update(b"\x00")
    digest.update(json.dumps(list(resolved), separators=(",", ":")).encode())
    digest.update(b"\x00")
    digest.update(json.dumps(goodbye).encode())
    return digest.hexdigest()


def compose_cached(
    *,
    style: Style,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frames: Sequence[str] = (),
    goodbye: str = "",
    variants: tuple[PlanVariant, ...] = (),
    on_stage: OnStage | None = None,
    executor: Executor | None = None,
) -> CuratedPlans:
    """One fixture paper, shared by content and safe to mutate at the caller."""
    if variants or on_stage is not None or executor is not None:
        return compose_plans(
            style=style,
            editorial=editorial,
            facts=facts,
            frames=frames,
            goodbye=goodbye,
            variants=variants,
            on_stage=on_stage,
            executor=executor,
        )
    resolved = tuple(frames) or tuple(frame.frame_id for frame in style.frames)
    key = compose_key(
        style=style, editorial=editorial, facts=facts, frames=resolved, goodbye=goodbye
    )
    cached = _MEMO.get(key)
    if cached is not None:
        _MEMO.move_to_end(key)
        return copy.deepcopy(cached)
    plans = compose_plans(
        style=style, editorial=editorial, facts=facts, frames=resolved, goodbye=goodbye
    )
    _MEMO[key] = copy.deepcopy(plans)
    while len(_MEMO) > MAX_ENTRIES:
        _MEMO.popitem(last=False)
    return plans


def clear() -> None:
    """Forget every memo entry, for a test that changes engine state the key cannot see."""
    _MEMO.clear()


__all__ = ["MAX_ENTRIES", "clear", "compose_cached", "compose_key"]
