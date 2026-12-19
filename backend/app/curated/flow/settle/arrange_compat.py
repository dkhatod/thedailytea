"""The old explicit-axis signatures and thin aliases kept for callers that learned them here.

Split out of `arrange.py` (which sat at its recorded budget) so the orchestration and the
compatibility shims each own a small module; `arrange.py` imports these names back, so
callers and tests that reach `arrange._rank` / `arrange._search_crowned` / `arrange.candidates`
keep working unchanged.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .. import candidate_walk
from ..choices import Candidate
from ..page_templates import CROWNED_CAST  # noqa: F401 - re-exported for crown test callers

Score = candidate_walk.Score
Rank = candidate_walk.Rank
Judge = candidate_walk.Judge
ComposeAt = candidate_walk.ComposeAt

#: The old callback shape, kept for tests and callers that pass arrangements explicitly.
OldComposeAt = Callable[
    [
        Style,
        EditorialPlan,
        Mapping[str, ItemFacts],
        Mapping[str, Cut],
        Frame,
        float,
        Mapping[str, str],
        Mapping[str, str],
        Mapping[int, str] | None,
    ],
    PagePlan,
]
SequenceReason = Callable[[PagePlan], Reason]


def candidates(plan: EditorialPlan, style: Style) -> list[dict[str, str]]:
    return candidate_walk.candidates(plan, style)


def templates_for(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    return candidate_walk.templates_for(plan)


def _candidate_compose(compose_at: OldComposeAt) -> ComposeAt:
    """Adapt the old explicit-axis callback to the candidate callback the walk uses."""

    def composed(style: Style, candidate: Candidate, facts, cuts, frame, step) -> PagePlan:
        return compose_at(
            style,
            candidate.plan,
            facts,
            cuts,
            frame,
            step,
            candidate.arrangements,
            candidate.templates,
            candidate.crowns,
        )

    return composed


def _search_crowned(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: OldComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    arrangements: Mapping[str, str],
    incumbent: (
        tuple[Candidate | Mapping[str, str], PagePlan, Rank]
        | tuple[Mapping[str, str], PagePlan, Rank]
    ),
) -> tuple[dict[str, str], PagePlan, Rank]:
    """Compatibility wrapper: crowns keep the old incumbent shape for old callers."""
    first, paper, rank = incumbent
    candidate = (
        first if isinstance(first, Candidate) else Candidate(dict(arrangements), {}, {}, plan)
    )
    chosen, paper, rank = candidate_walk.crowns(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        _candidate_compose(compose_at),
        cost,
        judge,
        incumbent=(candidate, paper, rank),
        template_desks=tuple(templates_for(plan)),
    )
    return dict(chosen.templates), paper, rank


def _stated_a_crown(paper: PagePlan, page: int) -> bool:
    return candidate_walk.stated_a_crown(paper, page)


def _crown_pins(paper: PagePlan, pages: Sequence[int]) -> dict[int, str]:
    return candidate_walk.crown_pins(paper, pages)


def _rank(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: OldComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    arrangements: Mapping[str, str],
    templates: Mapping[str, str],
    crowns: Mapping[int, str] | None = None,
    *,
    pinned_step: float | None = None,
) -> tuple[PagePlan, Rank]:
    """Compatibility wrapper: one candidate, old explicit-axis signature."""
    candidate = Candidate(dict(arrangements), dict(templates), dict(crowns or {}), plan)
    return candidate_walk.rank(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        _candidate_compose(compose_at),
        cost,
        judge,
        candidate,
        pinned_step=pinned_step,
    )


def _name(arrangements: Mapping[str, str], templates: Mapping[str, str]) -> str:
    parts = [f"{desk}:{name}" for desk, name in arrangements.items() if name]
    parts += [f"{desk}@{name}" for desk, name in templates.items() if name]
    return "+".join(parts)
