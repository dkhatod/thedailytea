"""Bounded cycle memory for the settle: fingerprint counts and one retained pass paper."""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan


class SettleVisits:
    def __init__(self) -> None:
        self._counts: dict[tuple[frozenset[tuple[str, int]], object], int] = {}
        self._archive: dict[frozenset[tuple[str, int]], tuple[int, EditorialPlan]] = {}
        self._caps: frozenset[tuple[str, int]] | None = None
        self._best: tuple[int, EditorialPlan, PagePlan] | None = None

    def record(
        self,
        caps: Mapping[str, int],
        fingerprint: object,
        plan: EditorialPlan,
        paper: PagePlan,
    ) -> tuple[EditorialPlan, PagePlan | None] | None:
        where = frozenset(caps.items())
        if where != self._caps:
            if self._caps is not None and self._best is not None:
                kept = self._archive.get(self._caps)
                if kept is None or self._best[0] > kept[0]:
                    self._archive[self._caps] = (self._best[0], self._best[1])
            self._caps = where
            self._best = None
        key = (where, fingerprint)
        count = self._counts.get(key, 0) + 1
        self._counts[key] = count
        richest = len(paper.printed_bodies)
        if self._best is None or richest > self._best[0]:
            self._best = (richest, plan, paper)
        if count < 2:
            return None
        archived = self._archive.get(where)
        if archived is not None and (self._best is None or archived[0] >= self._best[0]):
            return archived[1], None
        if self._best is None:
            return None
        return self._best[1], self._best[2]
