"""Anytime outer guard: stop the walk between commits, never inside a paper.

The compose engine's unit of work is one whole paper: a `_compose_at`, a settle pass, a
fill-ladder window. Zilberstein's interruptible/contract split puts the contract inside the
unit (a paper must be whole) and the interruptible boundary between units. This module is
that boundary: a `Budget` created by `guarded` (the `book.compose` decorator) is checked only
at loop heads — a walk step, a settle pass, a fill-ladder window start — so a loaded machine
can return the best paper completed so far without changing a single byte when the budget is
not hit.

A stop states one structured reason per stage, `layout.budget_expired {stage, steps}`, where
`steps` is the number of loop iterations completed before stopping. Checking only at a window
start keeps R10: a rung inside an already-started fill window is still measured, so a
below-target rung is never kept because the clock fired mid-scan.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from typing import Any, TypeVar

from app.curated.contracts.common import Reason

T = TypeVar("T")

Clock = Callable[[], float]

#: The clock `guarded_compose` uses; tests swap it without touching the stdlib module.
_CLOCK: Clock = time.monotonic


@dataclass
class Budget:
    """One compose call's deadline and the stages that stopped early."""

    deadline_s: float
    clock: Clock = time.monotonic
    started: float = field(default=0.0)
    reasons: list[Reason] = field(default_factory=list)
    _stages: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.started = self.clock()

    def expired(self) -> bool:
        return self.clock() >= self.started + max(0.0, self.deadline_s)

    def should_stop(self, stage: str, steps: int) -> bool:
        """Whether a loop head at `stage` (after `steps` completed) must stop now."""
        if not self.expired():
            return False
        if stage not in self._stages:
            self._stages.add(stage)
            self.reasons.append(
                Reason(
                    kind="layout",
                    code="layout.budget_expired",
                    params={"stage": stage, "steps": int(steps)},
                )
            )
        return True


_ACTIVE: ContextVar[Budget | None] = ContextVar("curated_compose_budget", default=None)


def active() -> Budget | None:
    return _ACTIVE.get()


@contextmanager
def use(deadline_s: float | None, clock: Clock | None = None) -> Iterator[Budget | None]:
    """Run a block under a deadline budget (the decorator uses this; tests drive it directly)."""
    budget = Budget(float(deadline_s), clock=clock or _CLOCK) if deadline_s is not None else None
    token = _ACTIVE.set(budget)
    try:
        yield budget
    finally:
        _ACTIVE.reset(token)


def should_stop(stage: str, steps: int) -> bool:
    """The loop-head question; False at zero cost when no budget is active."""
    budget = _ACTIVE.get()
    return budget is not None and budget.should_stop(stage, steps)


def guarded(items: Any, stage: str) -> Iterator[Any]:
    """Yield loop items, stopping after the first ones completed when the budget expires.

    The first item always runs: a walk must compose at least one paper before it can stop
    with a best-so-far, and a paper is never left half-made.
    """
    for index, item in enumerate(items):
        if index and should_stop(stage, index):
            return
        yield item


def guarded_compose(fn: Any) -> Any:
    """Run a compose call under its `deadline_s` budget and attach the stated reasons."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        deadline = kwargs.get("deadline_s")
        if deadline is None:
            return fn(*args, **kwargs)
        token_budget = Budget(float(deadline), clock=_CLOCK)
        token = _ACTIVE.set(token_budget)
        try:
            result = fn(*args, **kwargs)
        finally:
            _ACTIVE.reset(token)
        if token_budget.reasons and hasattr(result, "findings"):
            return result.model_copy(update={"findings": [*result.findings, *token_budget.reasons]})
        return result

    return wrapper
