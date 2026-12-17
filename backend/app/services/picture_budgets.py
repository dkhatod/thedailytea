"""One run's model-pass budgets: the subject, the matte, and what an admission costs.

Split out of `picture_passes` when that module reached its 482-line ceiling: the budgets are one
responsibility (a run's allowance, counted under a lock because one slice measures pictures in
threads) and `picture_passes` spends them.
"""

from __future__ import annotations

import threading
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
