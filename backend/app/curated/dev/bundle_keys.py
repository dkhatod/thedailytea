"""Identity for a review-station bundle: its path or variant and its plan/facts digest."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any


def plan_digest(plan: Any, pool: Sequence[Any]) -> str:
    """The plan and its facts as one content key: distinct plans never share a cache entry."""
    from app.curated.flow.memo import MeasureMemo

    memo = MeasureMemo()
    return memo.digest(plan) + memo.facts_digest({one.item_id: one for one in pool})


def station_keys(plans: Sequence[tuple[str, Any, Any]]) -> list[str]:
    """The bundle keys for one station run: the name, or the name and digest where it repeats."""
    many = Counter(name for name, _plan, _pool in plans)
    return [
        name if many[name] == 1 else f"{name}-{plan_digest(plan, pool)[:12]}"
        for name, plan, pool in plans
    ]
