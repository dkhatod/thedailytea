"""The walk composes templates only where they can change a page, and keeps its budget.

Study curated-prune-2026-12-16: 16 template candidates / 80 composes per issue over five warm
issues, 0 wins, every compose printing the incumbent arrangement paper byte-for-byte, 22.9 s/issue
(48.2 % of compose); re-run at base 8c4d8e04f: 17.8 s/issue (45.1 %). The private corpus then
falsified the skip (quiet-2026-11-10 phone briefing_lead, watching-2026-11-15 a4 display_page:
backend/tests/test_curated_template_wins.py): flow/template_offers.py gates the family to the
fitting alternatives so a no-second-template day still spends zero candidates. ADR-0088 am. 38.
"""

from __future__ import annotations

from collections import Counter
from functools import wraps
from typing import Any

import pytest

from app.curated.flow import axes, candidate_walk, settle
from app.curated.styles import load_style
from tests.curated_critic_fixture import FRAME, page, plan_of
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact


def test_the_walk_spends_no_template_candidate_and_keeps_its_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The template family is not composed, and pruning it leaves the axis budget intact.

    The blind format-name family (`templates_for(plan)` format names times steps) still counts in
    the allowance's denominator, so `layout.candidate_budget` keeps its bound: a budget must not
    shrink when an unrelated family gets cheaper (docs/composition-engine-decisions.md,
    14 December 2026: a budget is an input, never a percentage of work).
    """
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    steps = (0.0, 0.5)
    paper = plan_of([page(1)])

    counts: Counter[str] = Counter()
    allowance: list[int] = []
    real_templates = candidate_walk.templates
    real_trials = axes.trials

    @wraps(real_templates)
    def counting_templates(*args: Any, **kwargs: Any) -> Any:
        counts["template_calls"] += 1
        return real_templates(*args, **kwargs)

    @wraps(real_trials)
    def counting_trials(**kwargs: Any) -> Any:
        counts["composes_before_axes"] = counts["composes"]
        allowance.append(kwargs["allowance"])
        return real_trials(**kwargs)

    def compose_at(*args: Any) -> Any:
        counts["composes"] += 1
        return paper

    def cost(*args: Any) -> float:
        return 100.0

    def judge(one: Any, _frame: Any) -> tuple[float, ...]:
        return (1.0, 1.0, 1.0, 0.0, 1.0)

    monkeypatch.setattr(candidate_walk, "templates", counting_templates)
    monkeypatch.setattr(axes, "trials", counting_trials)
    settle.arrange.walked(
        style=style,
        plan=plan,
        facts=facts,
        cuts={},
        frame=FRAME,
        steps=steps,
        compose_at=compose_at,
        cost=cost,
        judge=judge,
    )
    family = sum(len(names) for names in candidate_walk.templates_for(plan).values())
    arrangements = len(candidate_walk.candidates(plan, style))
    declined = len(settle.arrangement_offer.arrangement_offers(plan, style)) - arrangements
    expected = int((arrangements + declined + family) * len(steps) * 0.10)
    assert counts["template_calls"] == 0, "the walk spent a template candidate"
    assert counts["composes_before_axes"] == arrangements * len(steps), counts
    assert allowance == [expected], (allowance, expected)


def test_the_walk_composes_only_the_templates_that_can_change_the_paper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When the material opens on a second template, the walk composes only that offer.

    The gate (`candidate_walk.template_offers`) names the fitting alternatives to the desk's
    first-fit template; the walk hands them to `candidate_walk.templates`, spending one candidate
    per offered name and step. A day where no second template fits spends none (above), so the
    template family costs only where a template can change the printed paper.
    """
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    steps = (0.0, 0.5)
    paper = plan_of([page(1)])

    counts: Counter[str] = Counter()
    offers_seen: list[Any] = []
    real_templates = candidate_walk.templates
    real_trials = axes.trials

    @wraps(real_templates)
    def counting_templates(*args: Any, **kwargs: Any) -> Any:
        counts["template_calls"] += 1
        offers_seen.append(kwargs.get("offers"))
        return real_templates(*args, **kwargs)

    @wraps(real_trials)
    def counting_trials(**kwargs: Any) -> Any:
        counts["composes_before_axes"] = counts["composes"]
        return real_trials(**kwargs)

    def compose_at(*args: Any) -> Any:
        counts["composes"] += 1
        return paper

    def cost(*args: Any) -> float:
        return 100.0

    def judge(one: Any, _frame: Any) -> tuple[float, ...]:
        return (1.0, 1.0, 1.0, 0.0, 1.0)

    monkeypatch.setattr(
        candidate_walk, "template_offers", lambda *a, **k: {"news": ("briefing_lead",)}
    )
    monkeypatch.setattr(candidate_walk, "templates", counting_templates)
    monkeypatch.setattr(axes, "trials", counting_trials)
    settle.arrange.walked(
        style=style,
        plan=plan,
        facts=facts,
        cuts={},
        frame=FRAME,
        steps=steps,
        compose_at=compose_at,
        cost=cost,
        judge=judge,
    )
    arrangements = len(candidate_walk.candidates(plan, style))
    assert counts["template_calls"] == 1, "the walk did not compose the offered template"
    assert offers_seen == [{"news": ("briefing_lead",)}], offers_seen
    assert counts["composes_before_axes"] == (arrangements + 1) * len(steps), counts


def test_settle_arrange_keeps_no_compatibility_surface() -> None:
    """The walk and template offers own their names; settle.arrange carries no old aliases."""
    import importlib.util

    from app.curated.flow import template_offers

    assert importlib.util.find_spec("app.curated.flow.settle.arrange_compat") is None
    assert not hasattr(settle, "arrange_compat")
    assert candidate_walk.templates_for is template_offers.templates_for
    for name in (
        "_candidate_compose",
        "_crown_pins",
        "_name",
        "_rank",
        "_search_crowned",
        "_stated_a_crown",
        "candidates",
        "templates_for",
        "CROWNED_CAST",
        "OldComposeAt",
    ):
        assert not hasattr(settle.arrange, name), f"settle.arrange still exposes {name}"
