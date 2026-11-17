"""Departments as named arrangements, and the judge that keeps the best one (DK0404).

The owner's direction (plan §8.0, the mixed spreads approved): a department is not one template
but a few named arrangements drawn from `mixed.html`, and the day's material decides which one
fits. This module names them, composes the ones today's items can fill, and keeps the one the
rhythm judge scores best; the choice is written on the plan as a structured reason, so a reader
of the record sees what was tried and what won.

The loop is greedy by department: one department at a time, its own options tried with the rest
at the arrangement that already won. A department's arrangement changes the whole paper's pages,
so a full product of every department's options would grow with the square of the corpus; a
greedy walk is one compose an option, and the judge is the only voice that decides.

Nothing here draws: the blocks are the style's, `desks.py` prints a format's rows, and the
composition is `book._compose_at`, which this module is handed as a callable (it never imports
`book`, so `book` may import this).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .desks import NEWS_BAND, NEWS_COLUMNS, WATCH_GRID, WATCH_HERO

#: The arrangement a department prints in when nothing else is chosen, and the others it may
#: try. A department with one arrangement is one name; the judge never sees a difference.
#: A briefing prints in the frame's two columns by default: a band is one 520 px column, and on
#: a full page that leaves half the sheet white (the owner's "no wasted white space", §8.0).
#: The rows-only arrangements are the default until a module proves itself on the day: the
#: judge keeps a module only when the spreads it makes score better (§15 rules 3-4, DK0404).
DEFAULTS: dict[str, str] = {
    "news": NEWS_BAND,
    "watching": WATCH_GRID,
    "more": "digest_band",
}
OPTIONS: dict[str, tuple[str, ...]] = {
    "news": (NEWS_BAND, NEWS_COLUMNS),
    "watching": (WATCH_GRID, WATCH_HERO),
    "more": ("digest_band", "digest_columns"),
}

#: The departments this round arranges, in the reading order the plan gives.
ORDER = ("news", "watching", "more")

#: The structured reason a chosen arrangement leaves on the plan (`layout` kind, `reason` params
#: are scalars: the names and the scores, never a nested structure).
CHOSEN = "arrangement.chosen"

#: What `_compose_at` looks like here: one composition at one scale, with an arrangement map.
#: The rhythm judge's score for a composed plan, handed in from above `flow`: flow never
#: imports the critic (import-linter), so the caller passes `critic.rhythm.score`.
Judge = Callable[[PagePlan, Frame], float]

ComposeAt = Callable[
    [
        Style,
        EditorialPlan,
        Mapping[str, ItemFacts],
        Mapping[str, Cut],
        Frame,
        float,
        Mapping[str, str],
    ],
    PagePlan,
]


def candidates(plan: EditorialPlan) -> list[dict[str, str]]:
    """The arrangement maps to try, in order: one default, then one change a department a time.

    A department the plan does not print is not tried: a paper with no watching has nothing to
    arrange there, and trying it would compose the same pages twice.
    """
    printed = {desk.desk_id for desk in plan.desks if desk.item_ids}
    maps = [dict(DEFAULTS)]
    for desk in ORDER:
        if desk not in printed:
            continue
        for option in OPTIONS.get(desk, ()):
            if option != DEFAULTS.get(desk):
                maps.append({**DEFAULTS, desk: option})
    return maps


def choose(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None = None,
) -> PagePlan:
    """Compose every arrangement that fits, and keep the one the rhythm judge scores best.

    A candidate's score is the share of spreads that pass every rhythm check; the edition's own
    cost (`book._cost`) breaks a tie, because two passing papers still differ in how much white
    they leave. The winner carries the reason: its name, its score, and every candidate tried.
    """
    best: tuple[tuple[float, float], str, PagePlan] | None = None
    tried: list[str] = []
    for arrangements in candidates(plan):
        name = _name(arrangements)
        tried.append(name)
        composed, at = _best_at(
            style, plan, facts, cuts, frame, steps, arrangements, compose_at, cost
        )
        score = judge(composed, frame) if judge is not None else 0.0
        rank = (score, -cost(composed, at, style, frame))
        if best is None or rank > best[0]:
            best = (rank, name, composed)
    if best is None:  # pragma: no cover - `candidates` is never empty
        raise ValueError("no arrangement to choose from")
    rank, name, composed = best
    reason = Reason(
        kind="layout",
        code=CHOSEN,
        params={
            "name": name,
            "score": round(rank[0], 4),
            "tried": ",".join(tried),
        },
    )
    return composed.model_copy(update={"findings": [*composed.findings, reason]})


def _name(arrangements: Mapping[str, str]) -> str:
    """A candidate's name: the arrangements it states, in the order the plan reads them."""
    return "+".join(f"{desk}:{name}" for desk, name in arrangements.items() if name)


def _best_at(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    arrangements: Mapping[str, str],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
) -> tuple[PagePlan, float]:
    """One arrangement at the scale the style fills best: the composition and the step it took."""
    best: tuple[float, float, PagePlan] | None = None
    for step in steps:
        composed = compose_at(style, plan, facts, cuts, frame, step, arrangements)
        charged = cost(composed, step, style, frame)
        if best is None or charged < best[0]:
            best = (charged, step, composed)
    if best is None:  # pragma: no cover - `steps` is never empty
        raise ValueError("the style names no scale to compose at")
    return best[2], best[1]
