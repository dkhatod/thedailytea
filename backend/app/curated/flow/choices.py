"""The identity of one composed choice (ONE JUDGE, design §3.1).

A candidate is a *complete paper*, never one style record in isolation. It names the
arrangements, templates and crowns the walk has already accepted, and carries the editorial
variant and cover choice this trial adds. Reasons travel with the candidate so the critic can
read them on the composed plan before it ranks the paper.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan

from .furniture.covers import CoverName


class Variant(Protocol):
    """The editor-internal variant, seen through the fields the flow needs."""

    @property
    def axis(self) -> str: ...

    @property
    def reason(self) -> Reason: ...

    @property
    def lead_reason(self) -> Reason: ...

    @property
    def plan(self) -> EditorialPlan: ...


@dataclass(frozen=True)
class Candidate:
    """One paper the judge may keep, with the reasons that made it admissible."""

    arrangements: Mapping[str, str]
    templates: Mapping[str, str]
    crowns: Mapping[int, str]
    plan: EditorialPlan
    cover: CoverName | None = None
    reasons: tuple[Reason, ...] = ()

    def name(self) -> str:
        """The trial name printed on `arrangement.chosen`'s `tried` scalar."""
        parts = [f"{desk}:{name}" for desk, name in self.arrangements.items() if name]
        parts += [f"{desk}@{name}" for desk, name in self.templates.items() if name]
        route = self.plan.art.route
        if route is not None:
            parts.append(f"@form:{route.route_id}:{route.rung}")
        if self.plan.lead is not None:
            parts.append(f"@lead:{self.plan.lead}")
        if self.cover is not None:
            parts.append(f"@cover:{self.cover}")
        return "+".join(parts)
