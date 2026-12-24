"""The arrangements a style offers each printed department, and the one map the walk composes.

A department's `score.desk_options` row names the arrangements a designer allows, the default
first; no desk name is known here, so a new section adds the row and joins with no Python branch
and a style without a Score keeps its old empty arrangement.

The walk composes the first map only (`candidates`). The composer never reads the arrangement map
(`section_types.Built.arrangements` has no reader), so every option prints the default's paper
and ties its rank: study curated-prune-2026-12-16 re-run on the templates-pruned tree measured the
news desk's `brief_columns` option at 0 wins in 10 warm candidates (0/12 with the cold
pool-filling issue 0), 50/50 composes printing the default's paper and 10/10 rank tuples equal.
`arrangement_offers` keeps the declared offer, which still counts in the allowance's denominator
(`arrange.walked`); ADR-0088 amendment 39.
"""

from __future__ import annotations

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.style import Style

CHOSEN = "arrangement.chosen"


def arrangement_offers(plan: EditorialPlan, style: Style) -> list[dict[str, str]]:
    """Every arrangement map the style declares for the printed desks, the default first."""
    options = style.score.desk_options if style.score is not None else {}
    defaults = {desk: names[0] for desk, names in options.items() if names}
    maps: list[dict[str, str]] = [dict(defaults)]
    printed = {desk.desk_id for desk in plan.desks if desk.item_ids}
    for desk in plan.desks:
        if desk.desk_id not in printed:
            continue
        for option in options.get(desk.desk_id, ())[1:]:
            if option != defaults.get(desk.desk_id):
                maps.append({**defaults, desk.desk_id: option})
    return maps


def candidates(plan: EditorialPlan, style: Style) -> list[dict[str, str]]:
    """The one arrangement map the walk composes: each printed desk's declared default."""
    return arrangement_offers(plan, style)[:1]


def declined_offers(plan: EditorialPlan, style: Style) -> int:
    """The arrangement maps the walk offers and declines; the allowance still counts them.

    A cheaper walk must never shrink the editorial axes' bound (`layout.candidate_budget`,
    docs/composition-engine-decisions.md, 14 December 2026): the options beside each desk's
    default keep their place in the denominator of `arrange.walked`'s budget.
    """
    return len(arrangement_offers(plan, style)) - 1
