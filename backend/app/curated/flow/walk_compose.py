"""The walk's compose callbacks: one place that records candidate identity, cost and count.

Each family composes through a callback that remembers the candidate's identity and records the
step's cost under it. `charge` decides whether the call also counts in the allowance
denominator: the template family is charged once as its offer (`offered`), not once as offer and
once as work performed (docs/decisions.md: a budget is an input, never a percentage of work).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from . import compose_batch
from .choices import Candidate
from .search import ComposeAt

Cost = Callable[[PagePlan, float, Style, Frame], float]


class WalkComposes:
    """The walk's compose callbacks and its allowance counter."""

    def __init__(
        self,
        compose_at: ComposeAt,
        identity_of: Callable[[Candidate], str],
        cost: Cost,
    ) -> None:
        self.compose_at = compose_at
        self.identity_of = identity_of
        self.cost = cost
        self.calls = 0
        self.last_identity = ""
        self.step_costs: dict[str, dict[float, float]] = {}

    def counted(self) -> ComposeAt:
        """A compose that counts in the allowance denominator."""
        return self._sized(charge=True)

    def offered(self) -> ComposeAt:
        """A compose whose family is already charged as its offer in the denominator."""
        return self._sized(charge=False)

    def charged(self, paper: PagePlan, step: float, style: Style, frame: Frame) -> float:
        """The step's cost, recorded under the last composed candidate's identity."""
        charged = self.cost(paper, step, style, frame)
        self.step_costs.setdefault(self.last_identity, {})[step] = charged
        return charged

    def costs_for(self, identity: str) -> dict[float, float]:
        return self.step_costs.get(identity, {})

    def record_trial(self, identity: str, step: float, charged: float) -> None:
        """A precomputed trial: one charged compose at its pinned step."""
        self.calls += 1
        self.step_costs.setdefault(identity, {})[step] = charged

    def _sized(self, *, charge: bool) -> ComposeAt:
        def compose_one(
            used_style: Style, trial: Candidate, used_facts, used_cuts, used_frame, step
        ) -> PagePlan:
            if charge:
                self.calls += 1
            self.last_identity = self.identity_of(trial)
            return self.compose_at(
                used_style, trial, used_facts, used_cuts, used_frame, step
            )

        def scale_batch(
            style: Style,
            chosen: Candidate,
            facts: Mapping[str, ItemFacts],
            cuts: Mapping[str, Cut],
            frame: Frame,
            step_list: Sequence[float],
            _ignored_cost: Cost,
        ) -> tuple[list[tuple[float, float]], PagePlan, float, float]:
            """A scale walk's composes in one batch: the same count and cost ledger as serial.

            The batch measures with the pure `cost`; this records the charges under the
            candidate's identity, charges one call per step and returns the winning paper. A direct
            caller's compose carries no `.batch` (only `book._compose_at` builds one), so the steps
            measure here serially, in step order, with the same count and cost ledger.
            """
            raw_batch = getattr(self.compose_at, "batch", None)
            if raw_batch is None:
                charges, paper, step, charged = compose_batch.serial_steps(
                    self.compose_at, style, chosen, facts, cuts, frame, step_list, self.cost
                )
            else:
                charges, paper, step, charged = raw_batch(
                    style, chosen, facts, cuts, frame, step_list, self.cost
                )
            if charge:
                self.calls += len(step_list)
            identity = self.identity_of(chosen)
            self.last_identity = identity
            bucket = self.step_costs.setdefault(identity, {})
            for one, value in charges:
                bucket[one] = value
            return charges, paper, step, charged

        cast(Any, compose_one).batch = scale_batch
        return compose_one
