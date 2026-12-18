"""Time the curated composer's families and hand them out through one callback.

`timed` measures the work already wrapped at a call site and reports `(name, ms)`; `None`
is a no-op so a compose without listeners pays no clock read. `StageTotals` sums every
report of one compose job so `on_stage` hears each family once per job — the report's unit
is a compose job, never a candidate composition call.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

#: The one callback shape: family stage name and the aggregated milliseconds spent in it.
OnStage = Callable[[str, int], None]


@contextmanager
def timed(on_stage: OnStage | None, name: str) -> Iterator[None]:
    """Report how long the wrapped work took; never changes what it did."""
    if on_stage is None:
        yield
        return
    started = time.monotonic()
    try:
        yield
    finally:
        on_stage(name, round((time.monotonic() - started) * 1000))


class StageTotals:
    """Sum one compose job's family timings across calls and frames, then report each once."""

    def __init__(self, on_stage: OnStage | None) -> None:
        self._on_stage = on_stage
        self._ms: dict[str, int] = {}

    @property
    def sink(self) -> OnStage | None:
        """The callback the flow reports into, or None when nobody listens."""
        return self.add if self._on_stage is not None else None

    def add(self, name: str, ms: int) -> None:
        self._ms[name] = self._ms.get(name, 0) + ms

    def __enter__(self) -> StageTotals:
        return self

    def __exit__(self, *_exc: object) -> None:
        if self._on_stage is None:
            return
        for name, ms in self._ms.items():
            self._on_stage(name, ms)
