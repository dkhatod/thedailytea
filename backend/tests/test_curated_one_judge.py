"""The one judge: form, lead and cover trials join the arrangement walk on real days.

The trials use a stub judge whose first-tier readings are equal, so the test can name the
axis that decided. The stub never reads prose: it reads the structured reasons the composer
states on the plan, the same records the reader's critic reads.
"""

from __future__ import annotations

from app.curated.flow import book
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition
from tests.test_curated_editor_corpus import requires_corpus
from tests.test_curated_emitters import _programme_item, _two_route_style

# A judge states ten keys (pass, entry, clarity, four costs, form, cover, contour);
# `flow.rank` inserts the edition cost second, so form lands at 8 and cover at 9.
FLAT = (1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


def _rank(*, passing: float = 1.0, cost: float = -10.0, form: float = 0.0):
    """One full judge rank, with the new keys at positions 8, 9 and 10."""
    return (passing, cost, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, form, 1.0, 0.0)


def _stub(**prefer: str):
    """A judge that states equal first-tier keys and one preferred new-axis key."""

    def judge(paper, frame):
        del frame
        values = list(FLAT)
        for reason in paper.findings:
            if (
                prefer.get("form")
                and reason.code == "route.selected"
                and reason.params.get("route_id") == prefer["form"]
            ):
                values[7] = 1.0
            if (
                prefer.get("cover")
                and reason.code == "layout.cover_admissible"
                and reason.params.get("name") == prefer["cover"]
            ):
                values[8] = 1.0
        return tuple(values)

    return judge


def _body(paper):
    """Everything F2 must keep: pages, primitives, reading order and ledger."""
    return (
        [page.model_dump(mode="json") for page in paper.pages],
        [one.model_dump(mode="json") for one in paper.reading_order],
        paper.ledger.model_dump(mode="json") if paper.ledger is not None else None,
    )


@requires_corpus
def test_one_day_loader_names_only_the_day_it_was_asked_for() -> None:
    from app.curated.probes.review import one_day_plans

    days = one_day_plans("watching-2026-11-15")
    assert [name for name, _, _ in days] == ["watching-2026-11-15"]
    assert days[0][1].features, "the named day has no material to compose"


def test_a_new_axis_is_refused_when_a_first_tier_key_worsens() -> None:
    from app.curated.flow.candidate_walk import accepts

    incumbent = _rank()
    trial = _rank(passing=0.9, form=1.0)
    assert not accepts(incumbent, trial, slot=8), "a form cannot buy a lower pass share"


def test_a_new_axis_wins_within_the_edition_cost_tolerance() -> None:
    from app.curated.flow.candidate_walk import accepts

    incumbent = _rank()
    within = _rank(cost=-10.5, form=1.0)
    over = _rank(cost=-11.5, form=1.0)
    assert accepts(incumbent, within, slot=8)
    assert not accepts(incumbent, over, slot=8), "+10% is a bound"


@requires_corpus
def test_a_one_form_day_keeps_its_body_and_names_the_new_findings(monkeypatch) -> None:
    from app.curated.editor.edition_plan import make_plan_set
    from app.curated.probes.review import one_day_edition

    monkeypatch.setattr(book, "_cost", lambda *args, **kwargs: 1.0)
    day = one_day_edition("quiet-2026-11-10", desks=True)
    style = load_style()
    facts = {item.item_id: item for item in day.pool}
    base = book.compose(
        style=style,
        plan=day.plan,
        facts=facts,
        cuts=book.cuts_for(style),
        frame_id="a4",
        judge=_stub(),
    )
    variants = make_plan_set(day.edition, cut_rule=style.body_cut, style=style)
    chosen = book.compose(
        style=style,
        plan=day.plan,
        facts=facts,
        cuts=book.cuts_for(style),
        frame_id="a4",
        judge=_stub(),
        variants=variants.variants,
    )
    assert _body(chosen) == _body(base), "one admissible axis must not move the paper"
    codes = [one.code for one in chosen.findings]
    assert "layout.cover_admissible" in codes
    assert "editor.lead_eligible" in codes


def test_a_rundown_only_day_has_an_incumbent_without_a_lead() -> None:
    from app.curated.editor.edition_plan import make_plan_set
    from tests.curated_editor_fixtures import facts

    style = load_style()
    day = edition(facts("listed", minutes=10), source_treatment={"src1": "list_only"})
    variants = make_plan_set(day, cut_rule=style.body_cut, style=style).variants
    assert len(variants) == 1
    assert variants[0].plan.lead is None
    assert any("listed" in group.item_ids for group in variants[0].plan.rundown)


def test_a_second_form_wins_when_the_judge_prefers_it(monkeypatch) -> None:
    from app.curated.editor.edition_plan import make_plan_set

    monkeypatch.setattr(book, "_cost", lambda *args, **kwargs: 1.0)
    items = [_programme_item("ep-1", 1, 9), _programme_item("ep-2", 2, 9)]
    day = edition(
        *items,
        source_desks={"src1": "anime"},
        favourites=([items[0].creator.creator_id], []),
    )
    style = _two_route_style()
    facts = {item.item_id: item for item in day.pool}
    variants = make_plan_set(day, cut_rule=style.body_cut, style=style)
    assert any(
        one.axis == "form"
        and one.plan.art.route is not None
        and one.plan.art.route.route_id == "anime.alt"
        for one in variants.variants
    )
    chosen = book.compose(
        style=style,
        plan=variants.variants[0].plan,
        facts=facts,
        cuts=book.cuts_for(style),
        frame_id="a4",
        judge=_stub(form="anime.alt"),
        variants=variants.variants,
    )
    routes = [one.params.get("route_id") for one in chosen.findings if one.code == "route.selected"]
    assert "anime.alt" in routes, "the stub-preferred form did not win"
    comparison = next(one for one in chosen.findings if one.code == "layout.judge_comparison")
    assert comparison.params["key"] == "form"


@requires_corpus
def test_a_weaker_cover_the_judge_prefers_does_not_demote_the_day(monkeypatch) -> None:
    """The cover axis offers the rank's first cover alone (set 22 §5; set 21 §3b option b).

    Set 21 §3b gave the editor's cover rank the printed page: only the strongest admissible
    cover is a candidate, so the judge's cover key cannot buy a cheaper page with a lesser
    cover. This restatement replaces `test_a_second_cover_is_drawn_when_the_judge_prefers_it`,
    whose premise that decision overturns: that test is RED on the tree that made the rank bind
    (`assert 'sections' in ['video-lead']`), not a regression in the walk. The day still
    admits `sections` -- the refusal is the axis's, not the chooser's.
    """
    from app.curated.editor.edition_plan import make_plan_set
    from app.curated.flow.furniture.covers import covers_for, lead_family
    from app.curated.probes.review import one_day_edition

    monkeypatch.setattr(book, "_cost", lambda *args, **kwargs: 1.0)
    day = one_day_edition("watching-2026-11-15", desks=True)
    style = load_style()
    facts = {item.item_id: item for item in day.pool}
    variants = make_plan_set(day.edition, cut_rule=style.body_cut, style=style)
    plan = variants.variants[0].plan
    rank = [one.layout.name for one in covers_for(plan, facts, lead_family(style), style)]
    assert "sections" in rank[1:], "the day must admit a weaker cover for this to refuse one"
    chosen = book.compose(
        style=style,
        plan=plan,
        facts=facts,
        cuts=book.cuts_for(style),
        frame_id="a4",
        judge=_stub(cover="sections"),
        variants=variants.variants,
    )
    names = [
        one.params.get("name") for one in chosen.findings if one.code == "layout.cover_admissible"
    ]
    assert names == [rank[0]], "the judge's weaker preference demoted the day"


@requires_corpus
def test_a_second_stamp_leaves_the_composed_paper_unchanged() -> None:
    from app.curated.flow.compile_form_marks import apply_form_marks
    from app.curated.flow.composition import render_composition
    from app.curated.probes.review import one_day_edition
    from app.services.curated_compose import compose_plans

    day = one_day_edition("watching-2026-11-28", desks=True)
    style = load_style()
    plans = compose_plans(
        style=style,
        editorial=day.plan,
        facts={item.item_id: item for item in day.pool},
    )
    paper = plans.lead_frame
    # The stamp is compiled onto the plan the reader draws, so the paper it must leave
    # unchanged is the one this pass already drew: a second pass states the same marks.
    once = apply_form_marks(
        render_composition(paper, day.plan, plans.facts, style),
        day.plan.art,
        plans.facts,
        style,
    )
    again = apply_form_marks(
        render_composition(once, day.plan, plans.facts, style),
        day.plan.art,
        plans.facts,
        style,
    )
    assert again.model_dump(mode="json") == once.model_dump(mode="json")
