"""The identity of one composed choice (ONE JUDGE, design §3.1).

A candidate is a *complete paper*, never one style record in isolation. It names the
arrangements, templates and crowns the walk has already accepted, and carries the editorial
variant and cover choice this trial adds. Reasons travel with the candidate so the critic can
read them on the composed plan before it ranks the paper.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Protocol

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.score import EditionScore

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
    #: Style-declared treatments keyed by domain, e.g. `{"recipe": "news.front"}`.
    treatments: Mapping[str, str] = field(default_factory=dict)
    #: The flatplan record this candidate carries. Identity reads treatments, never this
    #: record: a ledger cannot be its own binding.
    score: EditionScore | None = None

    def name(self) -> str:
        """The trial name printed on `arrangement.chosen`'s `tried` scalar."""
        parts = [f"{desk}:{name}" for desk, name in self.arrangements.items() if name]
        parts += [f"{desk}@{name}" for desk, name in self.templates.items() if name]
        route = self.plan.art.route
        declared = (
            ("form", f"{route.route_id}:{route.rung}" if route is not None else None),
            ("lead", self.plan.lead),
            ("cover", self.cover),
            *sorted(self.treatments.items()),
        )
        parts += [f"@{name}:{value}" for name, value in declared if value]
        return "+".join(parts)

    def treatment(self, domain: str) -> str | None:
        """The style row a judge trial draws, when this candidate declares one."""
        return self.treatments.get(domain)

    def identity(self) -> str:
        """The printed paper this trial changes: prose reasons alone are not a candidate.

        The cover finding is included because the cover critic reads it; every other
        reason is emitted prose and cannot make two identical plans different choices.
        """
        cover_findings = sorted(
            json.dumps(one.model_dump(mode="json"), sort_keys=True)
            for one in self.reasons
            if one.code == "layout.cover_admissible"
        )
        payload = json.dumps(
            {
                "plan": self.plan.model_dump(mode="json"),
                "arrangements": self.arrangements,
                "templates": self.templates,
                "crowns": self.crowns,
                "cover": self.cover,
                "treatments": dict(sorted(self.treatments.items())),
                "cover_findings": cover_findings,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Composed:
    """One run's answer: the paper it kept, the choice that made it, and why it was kept.

    The ledger settles by composing again, and a second search would decide the same paper a
    second time (measured: 86% of every edition's compositions). `settled` moves the *plan* on —
    the words and their figures — and keeps everything that decides the paper: the step it was
    drawn at and the reasons the search states are replayed, not re-derived.
    """

    paper: PagePlan
    candidate: Candidate | None
    step: float
    #: The search's own findings (`judge_comparison`, `arrangement.chosen`), kept in order so a
    #: settling recomposition prints the reasons the reader was already given.
    trace: tuple[Reason, ...] = ()

    def settled(self, plan: EditorialPlan) -> Candidate | None:
        """The same choice on a new editorial plan; None when the walk made no choice at all."""
        if self.candidate is None:
            return None
        return replace(self.candidate, plan=plan)
