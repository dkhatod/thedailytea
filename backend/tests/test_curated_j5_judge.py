"""J5: style-declared axes, a per-axis key and a recipe trial on real inputs.

The tests name the seam, not a line. A candidate is a whole paper; the judge reads the
plan the reader gets, and a check that fails is stated as a structured reason.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.style import AxisSpec, CheckPredicate, Style
from app.curated.critic import checks
from app.curated.editor.edition_plan import make_plan, make_plan_set
from app.curated.flow import axes, settle
from app.curated.flow.choices import Candidate
from app.curated.flow.form_compose import selected_recipe
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, facts
from tests.test_curated_critic_fixture import FRAME, page, plan_of
from tests.test_curated_editor_corpus import requires_corpus


def _recipe_style() -> Style:
    """The house style plus a second admissible recipe and one declared judge axis."""
    style = load_style()
    original = style.form_recipes["news.front"]
    alternate = original.model_copy(update={"recipe_id": "news.alt"})
    # A trial drawer needs its plane stated by a form route; the house news row owns it.
    news_route = next(row for row in style.form_routes if row.route_id == "news.front")
    alternate_route = news_route.model_copy(
        update={"route_id": "news.alt.route", "drawer": "news.alt"}
    )
    axis = AxisSpec(
        name="recipe",
        source="treatment",
        domain="recipe",
        slot=11,
        checks=(CheckPredicate(path="lead.not_repeated", op="present"),),
    )
    return style.model_copy(
        update={
            "form_recipes": {**style.form_recipes, "news.alt": alternate},
            "form_routes": (*style.form_routes, alternate_route),
            "judge_axes": (axis,),
        }
    )


@requires_corpus
def test_a_real_desk_day_emits_a_lead_that_is_not_the_incumbent() -> None:
    from app.curated.probes.review import one_day_edition

    day = one_day_edition("watching-2026-11-15", desks=True)
    style = load_style()
    variants = make_plan_set(day.edition, cut_rule=style.body_cut, style=style).variants
    leads = {one.plan.lead for one in variants}
    assert len(leads) >= 2, "a real desk day still emits byte-identical lead plans"
    facts = {item.item_id: item for item in day.pool}
    for variant in variants:
        reason = next(
            one
            for one in settle.arrange.variant_reasons(variant, facts, style)
            if one.code == "editor.lead_eligible"
        )
        assert reason.params["item"] == variant.plan.lead


def test_candidate_identity_reads_a_treatment_not_a_decoy_reason() -> None:
    """F2: a prose reason on an unchanged plan is not a second candidate."""
    style = load_style()
    plan = make_plan(
        edition(
            facts("i1", minutes=8),
            facts("i2", minutes=7),
            source_desks={"src1": "news"},
        ),
        cut_rule=style.body_cut,
        style=style,
    )
    first = Candidate(
        {},
        {},
        {},
        plan,
        reasons=(Reason(kind="editor", code="editor.lead_eligible", params={"item": "i1"}),),
    )
    second = replace(
        first,
        reasons=(Reason(kind="editor", code="editor.lead_eligible", params={"item": "i2"}),),
    )
    assert first.identity() == second.identity()
    treated = replace(first, treatments={"recipe": "news.alt"})
    assert treated.identity() != first.identity()
    assert treated.name().endswith("@recipe:news.alt")


def test_a_recipe_axis_emits_one_treatment_and_names_its_budget() -> None:
    """F2/F4: a style row reaches the judge as one pinned treatment trial."""
    style = _recipe_style()
    day = edition(
        facts("i1", kind="article", minutes=8),
        facts("i2", kind="article", minutes=7),
        source_desks={"src1": "news"},
    )
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    day_facts = {item.item_id: item for item in day.pool}
    incumbent = Candidate({}, {}, {}, plan)
    trials, reasons = axes.trials(
        variants=(), incumbent=incumbent, facts=day_facts, style=style, allowance=1
    )
    treatments = [candidate.treatments for candidate, _ in trials]
    assert {"recipe": "news.alt"} in treatments, "no recipe candidate reached the judge"
    assert sum(1 for one in treatments if one == {"recipe": "news.alt"}) == 1
    assert all(axis.slot == 11 for candidate, axis in trials if candidate.treatments)
    assert any(one.code in {"layout.candidate_budget", "layout.no_alternative"} for one in reasons)


def test_the_recipe_pass_accepts_a_style_declared_drawer() -> None:
    """The treatment travels through the one recipe entry point, not a second author."""
    style = _recipe_style()
    day = edition(
        facts("i1", kind="article", minutes=8),
        facts("i2", kind="article", minutes=7),
        source_desks={"src1": "news"},
    )
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    chosen = selected_recipe(
        plan, style, {item.item_id: item for item in day.pool}, drawer="news.alt"
    )
    assert chosen is not None and chosen[2].recipe_id == "news.alt"


@requires_corpus
def test_a_trial_recipe_cannot_draw_on_another_routes_plane() -> None:
    """A judge trial with anime.grid may not render onto a news route's plane."""
    from app.curated.probes import review
    from app.curated.probes.review import one_day_edition

    style = load_style()
    grab = Path(review.CORPUS).parent / "grab"
    if not grab.is_dir():
        pytest.skip(f"the real grab days are not in this clone ({grab})")
    news = one_day_edition("live-2026-11-16-watching-grab", directory=grab, desks=True)
    assert news.plan.art.route is not None
    assert news.plan.art.route.route_id == "news.front"
    assert (
        selected_recipe(
            news.plan, style, {item.item_id: item for item in news.pool}, drawer="anime.grid"
        )
        is None
    )
    anime = one_day_edition("watching-2026-11-28", desks=True)
    chosen = selected_recipe(
        anime.plan, style, {item.item_id: item for item in anime.pool}, drawer="anime.grid"
    )
    assert chosen is not None and chosen[2].recipe_id == "anime.grid"


def test_the_comparison_names_the_axis_key() -> None:
    """F3: lead no longer borrows cover's key, and the reason says which key decided."""
    style = load_style()
    plan = make_plan(
        edition(facts("i1", minutes=8), source_desks={"src1": "news"}),
        cut_rule=style.body_cut,
        style=style,
    )
    axis = AxisSpec(name="lead", source="plan_variant", slot=11)
    before = (1.0, -10.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    after = (*before[:11], 1.0)
    reason = settle.arrange._comparison(
        Candidate({}, {}, {}, plan), Candidate({}, {}, {}, plan), before, after, axis
    )
    assert reason.params["key"] == "lead"
    assert reason.params["winner_value"] == 1.0


def test_check_candidates_are_registered_but_none_is_gated() -> None:
    """Q2(a): vocabulary and sentences exist; the shipped style enables no new axis."""
    style = load_style()
    for code in checks.CANDIDATE_CHECKS:
        assert code in style.reason_text
        assert style.reason_text[code].says
    assert not any(axis.name in checks.CANDIDATE_CHECKS for axis in style.judge_axes)


def test_a_check_failure_is_a_structured_reason_not_a_prose_claim() -> None:
    """F4: a deliberately false predicate fails and names the observed fact."""
    plan = plan_of([page(1)])
    axis = AxisSpec(name="recipe", source="treatment", domain="recipe", slot=11)
    predicate = CheckPredicate(path="lead.stated", op="present")
    assert checks.score(plan, (predicate,)) == 0.0
    reason = next(
        one
        for one in checks.findings(plan, ((axis, predicate),))
        if one.code == "critic.check_failed"
    )
    assert reason.kind == "critic"
    assert reason.params["axis"] == "recipe"
    assert reason.params["check"] == "lead.stated"
    assert reason.params["observed"] in (False, 0)


def test_the_judges_extra_slot_comes_from_the_declared_axis() -> None:
    """F4: the rank appended by the critic is the slot the guard reads."""
    from app.curated.critic.rhythm import score

    axis = AxisSpec(name="recipe", source="treatment", domain="recipe", slot=11)
    values = score(plan_of([page(1)]), FRAME, extra=(axis,))
    assert len(values) == 11
    assert values[10] in (0.0, 1.0)


def test_accepts_reads_an_axis_slot_not_a_hard_coded_axis() -> None:
    from app.curated.flow.candidate_walk import accepts

    base = (1.0, -10.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    better = (*base[:11], 1.0)
    assert accepts(base, better, slot=11)
    assert not accepts(base, base, slot=11)
