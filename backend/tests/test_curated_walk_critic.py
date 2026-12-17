"""The critic's findings ride the printing paper, in their one place, computed once.

`book.compose` used to run `judge.axis_findings` on every candidate it composed (the walk's
discarded trials included). The rank judge reads pages, never those findings, so the findings
are now computed on the paper that prints, by `compose_settle.with_critique`, which keeps
them after the composed paper's own reasons and before the walk's trace.
"""

from __future__ import annotations

from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan
from app.curated.flow.book import compose as compose_book
from app.curated.flow.compose_settle import with_critique
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact
from tests.curated_fixture import load_editions, load_facts


def _paper(findings: tuple[Reason, ...]) -> PagePlan:
    style = load_style()
    plans = compose_plans(style=style, editorial=load_editions()[0], facts=load_facts())
    plan = next(iter(plans.page_plans.values()))
    return plan.model_copy(update={"findings": list(findings)})


def test_with_critique_reads_only_the_composed_reasons_and_places_findings_before_trace() -> None:
    raw = Reason(kind="layout", code="raw", params={})
    trace = (Reason(kind="layout", code="trace", params={}),)
    critic = Reason(kind="critic", code="critic", params={})
    paper = _paper((raw, *trace))
    seen: list[Reason] = []

    def critique(one: PagePlan) -> PagePlan:
        seen.extend(one.findings)
        return one.model_copy(update={"findings": [*one.findings, critic]})

    chosen = with_critique(paper, trace, critique)
    assert seen == [raw], "the critic reads the composed reasons alone, never the walk's trace"
    assert [one.code for one in chosen.findings] == ["raw", "critic", "trace"]


def _day() -> tuple[Any, Any, Any, dict[str, Any]]:
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    return style, day, plan, {item.item_id: item for item in day.pool}


class _CountingJudge:
    """A rank judge that counts its axis findings: the walk's discarded trials must not pay."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, _paper: PagePlan, _frame: Any) -> tuple[float, ...]:
        return (0.5, 0.5, 0.5, 0.0, 0.0)

    def cast_pages(self, _paper: PagePlan, _frame: Any) -> tuple[int, ...]:
        return ()

    def axis_findings(self, paper: PagePlan, frame: Any = None) -> tuple[Reason, ...]:
        self.calls.append(paper.frame_id)
        return ()


def test_the_axis_findings_run_on_the_printing_paper_not_on_every_candidate() -> None:
    style, day_unused, plan, facts = _day()
    del day_unused
    judge = _CountingJudge()
    steps = list(style.fit.scale_steps) or [0.0]
    composed = compose_book(
        style=style, plan=plan, facts=facts, frame_id="a4", judge=judge, strict=True
    )
    assert len(steps) > 1
    # Old behaviour: one critique per composed candidate (the whole step walk, `len(steps)`
    # composes and every settle pass). Now the walk's winner is critiqued once and a hand-drawn
    # frame's pinned settle pass critiques only the paper its colophon numbers (a composed
    # frame critiques once, in `settle_winner`).
    assert len(judge.calls) <= 3 < len(steps) + 2
    assert composed.findings


def test_the_colophon_is_drawn_once_and_finish_paper_runs_once(monkeypatch) -> None:
    """One colophon inside the settle, appended once on the settled paper.

    The walk's own result carries the colophon it would print without a ledger; the settle
    recomposes the chosen paper and draws the colophon exactly once, in `finish_paper`,
    after every settling pass. Moving the colophon back inside the settle (`pinned` calls
    `_with_colophon`, `finish=None`) reds here: `settle_colophons` grows per pass and
    `finish` is zero.
    """
    from collections import Counter
    from functools import wraps
    from typing import Any

    from app.curated.flow import book

    counts: Counter[str] = Counter()
    with_colophon = book._with_colophon
    settle = book.settle_winner
    in_settle = [False]

    @wraps(with_colophon)
    def counting_colophon(*args: Any, **kwargs: Any) -> Any:
        counts["colophons"] += 1
        if in_settle[0]:
            counts["settle_colophons"] += 1
        return with_colophon(*args, **kwargs)

    @wraps(settle)
    def counting_settle(**kwargs: Any) -> Any:
        finish = kwargs.get("finish")
        if finish is not None:

            @wraps(finish)
            def counting_finish(*args: Any, **opts: Any) -> Any:
                counts["finish"] += 1
                return finish(*args, **opts)

            kwargs = {**kwargs, "finish": counting_finish}
        in_settle[0] = True
        try:
            return settle(**kwargs)
        finally:
            in_settle[0] = False

    monkeypatch.setattr(book, "_with_colophon", counting_colophon)
    monkeypatch.setattr(book, "settle_winner", counting_settle)
    style, _day_unused, plan, facts = _day()
    paper = compose_book(
        style=style, plan=plan, facts=facts, frame_id="a4", judge=_CountingJudge(), strict=True
    )
    assert paper.pages
    assert counts["finish"] == 1, counts
    assert counts["settle_colophons"] == 1, counts
    assert counts["colophons"] == 2, counts
