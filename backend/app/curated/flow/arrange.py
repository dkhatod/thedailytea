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

The page template is the second thing the judge decides (round 5): after the arrangements, one
department at a time tries every template its format offers (`deskflow.TEMPLATE_ORDER`), and
a template is kept only when the paper it makes scores better than the incumbent. The search
is bounded at one compose a department per step, never the product of both dimensions.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .deskflow import TEMPLATE_ORDER
from .desks import NEWS_BAND, NEWS_COLUMNS, WATCH_GRID, WATCH_HERO
from .templates import CROWNED_CAST

#: What the judge says about one composed paper: one number, or several, most important
#: first. `critic.rhythm.score` states four (the shares of passing, entered and clear spreads,
#: then minus the cast-of-equals penalty), so a paper whose spreads give the reader one place to
#: start can outrank a fuller one.
Score = float | tuple[float, ...]

#: The rank candidates are compared by: the judge's first number (the passing share), then the
#: edition's cost, then the judge's finer readings (`critic.rhythm.score` states the entry and
#: clarity shares, then the cast penalty, negative). The cost sits second, so a finer reading
#: never buys a passing spread.
Rank = tuple[float, ...]


def _numbers(one: Score) -> Rank:
    """A judge's answer as a rank prefix, whichever shape the judge states it in."""
    return tuple(one) if isinstance(one, tuple) else (one,)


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

#: What `_compose_at` looks like here: one composition at one scale, with an arrangement map,
#: a page-template map, and the crowned pages the judge named (`Mapping[page_n, item_id]`).
#: The rhythm judge's score for a composed plan, handed in from above `flow`: flow never
#: imports the critic (import-linter), so the caller passes `critic.rhythm.score`, whose
#: `cast_pages` attribute names the spreads the cast reading is about.
Judge = Callable[[PagePlan, Frame], Score]

ComposeAt = Callable[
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

#: One candidate's identity: the arrangement per desk, and the page template per desk. A desk
#: missing from `templates` prints the first template its material can open on (the fit rule).
Makeup = tuple[Mapping[str, str], Mapping[str, str]]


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


def templates_for(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    """The page templates each printed department may try, by desk id.

    A department composes its pages band by band only when it is not a feature desk: a feature
    pours, so it has no template to search and is left out. The names come from the format's
    own order, which is the order the fit rule reads them in.
    """
    return {
        desk.desk_id: TEMPLATE_ORDER[desk.format]
        for desk in plan.desks
        if desk.item_ids and desk.format in TEMPLATE_ORDER
    }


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
    """Compose every candidate that fits, and keep the one the rhythm judge scores best.

    A candidate's score is the share of spreads that pass every rhythm check; the edition's own
    cost (`book._cost`) breaks a tie, because two passing papers still differ in how much white
    they leave. The judge's first number ranks, then the edition's cost, then the judge's finer
    readings (`critic.rhythm.score`'s entry and clarity shares), so a finer reading never buys
    a passing spread. Two dimensions are searched greedily, one department at a time: the
    arrangements (DK0404), then the page template each department prints in (round 5). The
    incumbent of the second search is "the first template the material can open on", so a
    template prints only when the whole paper's score strictly improves.

    A third, last step answers the judge's crowd floor: when the incumbent paper still opens a
    spread on a field of equals the judge refuses (`rhythm.equal_cast`), one department at a time
    is asked to crown its lead, and the incumbent is not a candidate for that page — a crown that
    clears the floor is kept even when it costs clarity or white space (`_search_crowned`).
    """
    best, tried = _search_arrangements(
        style, plan, facts, cuts, frame, steps, compose_at, cost, judge
    )
    arrangements, composed, rank = best
    templates, composed, best_rank = _search_templates(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        compose_at,
        cost,
        judge,
        arrangements=arrangements,
        incumbent=(composed, rank),
    )
    templates, composed, best_rank = _search_crowned(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        compose_at,
        cost,
        judge,
        arrangements=arrangements,
        incumbent=(templates, composed, best_rank),
    )
    reason = Reason(
        kind="layout",
        code=CHOSEN,
        params={
            "name": _name(arrangements, templates),
            "score": round(best_rank[0], 4),
            # `best_rank` is `(passing, -cost, *finer)`: the entry share is the fourth number,
            # never the second, which is what the edition's white space cost it. The cast
            # penalty is the judge's last number and is stated as the share it is.
            "entries": round(best_rank[2], 4) if len(best_rank) > 2 else round(best_rank[0], 4),
            "clarity": round(best_rank[3], 4) if len(best_rank) > 3 else round(best_rank[0], 4),
            "cast": round(-best_rank[4], 4) if len(best_rank) > 4 else 0.0,
            "holes": round(-best_rank[5], 4) if len(best_rank) > 5 else 0.0,
            "zigzags": round(-best_rank[6], 4) if len(best_rank) > 6 else 0.0,
            "counter": round(-best_rank[7], 4) if len(best_rank) > 7 else 0.0,
            "tried": ",".join(tried),
        },
    )
    return composed.model_copy(update={"findings": [*composed.findings, reason]})


def _search_arrangements(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
) -> tuple[tuple[Mapping[str, str], PagePlan, Rank], list[str]]:
    """The arrangement map that ranks best, the paper it made, and every name tried."""
    best: tuple[Mapping[str, str], PagePlan, Rank] | None = None
    tried: list[str] = []
    for arrangements in candidates(plan):
        tried.append(_name(arrangements, {}))
        composed, rank = _rank(
            style, plan, facts, cuts, frame, steps, compose_at, cost, judge, arrangements, {}
        )
        if best is None or rank > best[2]:
            best = (arrangements, composed, rank)
    if best is None:  # pragma: no cover - `candidates` is never empty
        raise ValueError("no arrangement to choose from")
    return best, tried


def _search_templates(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    arrangements: Mapping[str, str],
    incumbent: tuple[PagePlan, Rank],
) -> tuple[dict[str, str], PagePlan, Rank]:
    """The page templates that beat the first fit, one department at a time.

    The walk is greedy: the departments before the one being tried keep the template that won
    for them. A template is kept only when it ranks strictly better than the incumbent, so a
    paper whose templates all score the same (every day when no judge is handed in) keeps the
    first-fit page it printed before this search existed.
    """
    chosen: dict[str, str] = {}
    composed, rank = incumbent
    for desk, names in templates_for(plan).items():
        for name in names:
            if name == chosen.get(desk):
                continue
            trial_templates = {**chosen, desk: name}
            paper, trial_rank = _rank(
                style,
                plan,
                facts,
                cuts,
                frame,
                steps,
                compose_at,
                cost,
                judge,
                arrangements,
                trial_templates,
                None,
            )
            if trial_rank > rank:
                chosen, composed, rank = trial_templates, paper, trial_rank
    return chosen, composed, rank


def _search_crowned(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    arrangements: Mapping[str, str],
    incumbent: tuple[dict[str, str], PagePlan, Rank],
) -> tuple[dict[str, str], PagePlan, Rank]:
    """Crown a department's judged cast of equals, one department at a time.

    The judge names the cast: `critic.rhythm.cast_pages` reads the same measure the failing row
    is about, so a paper with no cast names no page and the crowned pass never composes. That is
    what keeps a day the judge does not name byte-identical — the pour cannot crown on a hunch.

    **The floor is the acceptance test.** A judged page is one the reader must not get, so the
    incumbent is not a candidate for it: the measured p11 trade (dk0418) refused a crown that
    kept the pass share because it cost clarity (0.7143 -> 0.5714) and 78 px, and the seven-equal
    grid printed. Under the owner's ruling (19 November, capture c6006dd9) that choice does not
    exist. A trial is kept when it clears the named page, and among the trials that clear it the
    rank decides — so the crown is taken at the least cost the option set offers, and a crown
    that buys the floor with a passing spread still loses to one that does not.
    """
    chosen, composed, rank = incumbent
    measure = getattr(judge, "cast_pages", None) if judge is not None else None
    if judge is None or measure is None or len(rank) < 5 or rank[4] >= 0:
        return chosen, composed, rank
    # Score every crown trial at the scale the incumbent paper already took: a crown changes
    # the page it stands on, never the scale the whole edition fills at, so a trial that
    # re-picks its step would move pages the crown does not touch (`_best_at`).
    _, step = _best_at(
        style, plan, facts, cuts, frame, steps, arrangements, chosen, None, compose_at, cost
    )
    accepted: dict[str, dict[int, str]] = {}
    while True:
        named = tuple(measure(composed, frame))
        pins = _crown_pins(composed, named)
        desks = [one for one in _cast_desks(composed, pins) if one in templates_for(plan)]
        if not pins or not desks:
            return chosen, composed, rank
        step_paper = _crown_one_page(
            style,
            plan,
            facts,
            cuts,
            frame,
            steps,
            compose_at,
            cost,
            judge,
            arrangements,
            chosen,
            accepted,
            pins,
            desks,
            measure,
            len(named),
            step,
        )
        if step_paper is None:
            return chosen, composed, rank
        chosen, composed, rank, accepted = step_paper


def _crown_one_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge,
    arrangements: Mapping[str, str],
    chosen: Mapping[str, str],
    accepted: dict[str, dict[int, str]],
    pins: Mapping[int, str],
    desks: Sequence[str],
    measure: Callable[[PagePlan, Frame], Sequence[int]],
    named: int,
    step: float,
) -> tuple[dict[str, str], PagePlan, Rank, dict[str, dict[int, str]]] | None:
    """Crown the judged pages; keep the best-ranked trial that clears the floor.

    The walk is page by page because two crowns on one sheet can compete with the facing page's
    dominant: each accepted crown is recomposed into the next trial (the judge's cast pages are
    recomputed after every accepted crown), so a crown always stands on a page the judge still
    names. A trial that leaves the named page a field of equals is not a candidate however well
    it ranks — that is the floor. Among the trials that clear it, the rank decides.

    `named` is how many pages the incumbent names, and a trial must name fewer: the walk only
    ends because every accepted crown strictly shrinks the floor, so a crown that clears its own
    page by printing the field on another is not progress and is refused. Without that bound the
    walk can crown p, grow q, crown q and grow p for as long as the machine allows.
    """
    found: tuple[dict[str, str], PagePlan, Rank, dict[str, dict[int, str]]] | None = None
    for desk in desks:
        for page, item in pins.items():
            crown: dict[int, str] = {**dict(accepted.get(desk, {})), page: item}
            paper, trial_rank = _rank(
                style,
                plan,
                facts,
                cuts,
                frame,
                steps,
                compose_at,
                cost,
                judge,
                arrangements,
                {**chosen, desk: CROWNED_CAST},
                crown,
                pinned_step=step,
            )
            cleared = tuple(measure(paper, frame))
            if page in cleared or len(cleared) >= named:
                continue  # the floor stands on this page, or the crown only moved it
            if not _stated_a_crown(paper, page):
                continue  # the trial never crowned the page, so it is not the crowned paper
            if found is None or trial_rank > found[2]:
                found = (
                    {**chosen, desk: CROWNED_CAST},
                    paper,
                    trial_rank,
                    {**dict(accepted), desk: crown},
                )
    return found


def _stated_a_crown(paper: PagePlan, page: int) -> bool:
    """Whether the trial's paper actually crowned the page it was asked to crown.

    The filler crowns only when the judged page's own lead can take the crown band (it needs a
    still the page can draw, `crown.CrownedFiller._crowns`). A trial whose department printed
    its equal form under the sentinel template is **not** the crowned paper: it is the equal form
    recomposed with the department's searched template dropped, which is a different, worse paper
    (measured: the fullstory day grew 11 -> 13 pages, lost passing spreads, and stated no crown,
    `evidence/r10-lane1/heft_crowned.txt`). So the crown the paper states is the trial's proof
    that it crowned anything at all.
    """
    return any(
        one.code == "layout.desk_crowned" and one.params.get("page") == page
        for one in paper.findings
    )


def _crown_pins(paper: PagePlan, pages: Sequence[int]) -> dict[int, str]:
    """The item each judged cast page prints first, by page number: the crown's own lead.

    Read from the equal-form paper's primitives, in document order, so the crown takes the
    page's own first cell and never re-ranks the department. The cast pages come from the
    judge's own reading (`critic.rhythm.cast_pages`), which is the same measure its penalty
    charges for, so the pour and the judge can never disagree about which spread is crowned.
    """
    wanted = set(pages)
    pins: dict[int, str] = {}
    for page in paper.pages:
        if page.n not in wanted:
            continue
        for primitive in page.primitives:
            item_id = primitive.item_id or primitive.picture_item_id
            if item_id is not None:
                pins[page.n] = item_id
                break
    return pins


def _cast_desks(paper: PagePlan, pins: Mapping[int, str]) -> list[str]:
    """The departments that print the judged cast pages, in page order, once each.

    Read from the composed groups (`rundown:desk:<id>:...` for a cell, `page:desk:<id>` for a
    composed page), so the crowned pass asks only the department whose page the judge named.
    """
    found: dict[str, int] = {}
    for page in paper.pages:
        if page.n not in pins:
            continue
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if not group.startswith(("rundown:desk:", "page:desk:")):
                continue
            desk = group.split(":", 3)[2]
            found.setdefault(desk, page.n)
            break
    return [desk for desk, _ in sorted(found.items(), key=lambda one: one[1])]


def _rank(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    arrangements: Mapping[str, str],
    templates: Mapping[str, str],
    crowns: Mapping[int, str] | None = None,
    *,
    pinned_step: float | None = None,
) -> tuple[PagePlan, Rank]:
    """One candidate: the paper, and the rank the judge gave the edition it filled best at.

    The step is part of the candidate, not of the rank: `book._cost` picks the scale the style
    fills best, and the edition it charges is the one the judge sees. The judge's first number
    ranks, then the edition's cost, then the judge's finer readings (`critic.rhythm.score`
    states the entry and clarity shares and the cast penalty): the finer numbers break a tie the
    cost cannot, and never buy a passing spread with a clearer page (measured: ranking them ahead
    of the cost lost the live day's third passing spread, `evidence/dk0416/handoff.md`).

    The cast penalty is the fifth key on purpose, and the r9 eyes follow it. They are
    tie-breaks, not reorderings: the search stays neutral about which shape wins and only prefers
    a candidate that crowns one block, fills a cell, breaks a zig-zag or faces two still pages
    with one, when the passing spreads, the cost and the readings are the same
    (`evidence/dk0416/cast-penalty.py`, `evidence/r10-lane4/handoff.md`).
    """
    composed, at = _best_at(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        arrangements,
        templates,
        crowns,
        compose_at,
        cost,
        pinned_step=pinned_step,
    )
    numbers = _numbers(judge(composed, frame)) if judge is not None else (0.0,)
    charged = -cost(composed, at, style, frame)
    passing, finer = numbers[0], numbers[1:]
    return composed, (passing, charged, *finer)


def _name(arrangements: Mapping[str, str], templates: Mapping[str, str]) -> str:
    """A candidate's name: its arrangements, then the page template each desk searched to."""
    parts = [f"{desk}:{name}" for desk, name in arrangements.items() if name]
    parts += [f"{desk}@{name}" for desk, name in templates.items() if name]
    return "+".join(parts)


def _best_at(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    arrangements: Mapping[str, str],
    templates: Mapping[str, str],
    crowns: Mapping[int, str] | None,
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    *,
    pinned_step: float | None = None,
) -> tuple[PagePlan, float]:
    """One candidate at the scale the style fills best: the composition and the step it took.

    `pinned_step` composes only that scale, so a crown trial is scored at the incumbent's step
    instead of re-picking one: the crown may change the page it stands on, not the edition's
    scale.
    """
    best: tuple[float, float, PagePlan] | None = None
    for step in (pinned_step,) if pinned_step is not None else steps:
        composed = compose_at(
            style, plan, facts, cuts, frame, step, arrangements, templates, crowns
        )
        charged = cost(composed, step, style, frame)
        if best is None or charged < best[0]:
            best = (charged, step, composed)
    if best is None:  # pragma: no cover - `steps` is never empty
        raise ValueError("the style names no scale to compose at")
    return best[2], best[1]
