"""The walk's own reasons, split from `arrange.py` so its loop guards stay on budget."""

from __future__ import annotations

from typing import Any

from app.curated.contracts.common import Reason

from . import candidate_walk


def _comparison(incumbent: Any, trial: Any, before: Any, after: Any, axis: Any) -> Reason:
    """A new-axis win as a structured reason: names, key and numbers, never prose."""
    slot = axis.slot
    return Reason(
        kind="layout",
        code="layout.judge_comparison",
        params={
            "winner": trial.name(),
            "runner_up": incumbent.name(),
            "key": axis.name,
            "winner_value": round(after[slot], 4) if len(after) > slot else 0.0,
            "runner_value": round(before[slot], 4) if len(before) > slot else 0.0,
            **candidate_walk.diagnostics(before, after),
        },
    )
