"""The badness floor guard for one settling pass, split from `compose_settle`.

The floor is style data (`style.fit.badness_floor`) and the measurement is the judge's own
critic reading; the flow imports neither the critic nor a rank key. Unset or unmeasured,
the guard is inert.
"""

from __future__ import annotations

from collections.abc import Callable

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Style


class FloorGuard:
    """Keep the incumbent when a settled candidate exceeds the style's badness floor.

    A candidate above the floor is never chosen: the incumbent is returned with a
    `critic.badness_floor` reason naming `{badness, floor}`. The rank is untouched.
    """

    def __init__(
        self,
        style: Style,
        incumbent: PagePlan,
        badness: Callable[[PagePlan], float | None] | None,
    ) -> None:
        self.floor = style.fit.badness_floor
        self.incumbent = incumbent
        self.badness = badness

    def __call__(self, candidate: PagePlan) -> PagePlan:
        """The candidate when it clears the floor (or the guard is inert), else the incumbent."""
        if self.floor is None or self.badness is None:
            self.incumbent = candidate
            return candidate
        measured = self.badness(candidate)
        if measured is None:
            self.incumbent = candidate
            return candidate
        cost = float(measured)
        if cost <= self.floor:
            self.incumbent = candidate
            return candidate
        refusal = Reason(
            kind="critic",
            code="critic.badness_floor",
            params={"badness": round(cost, 3), "floor": self.floor},
        )
        return self.incumbent.model_copy(update={"findings": [*self.incumbent.findings, refusal]})
