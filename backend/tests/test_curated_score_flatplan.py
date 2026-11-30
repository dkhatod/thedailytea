"""Score: one typed flatplan ledger binds the choice, the paper and the reasons.

The falsifiers use the real corpus days named in the approved DESIGN; no input is filtered
to make a rig pass. A missing PictureFacts measurement is a real case too: it must be named,
never scored as zero.
"""

from __future__ import annotations

from itertools import pairwise

import pytest

from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.score import (
    ContourReading,
    EditionScore,
    Loudness,
    art_capacity,
)
from app.curated.contracts.style import Style
from app.curated.critic import sequence
from app.curated.editor.order import eligible_leads
from app.curated.editor.types import Placement
from app.curated.flow import search
from app.curated.flow.score import candidates, predict
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts, picture_of
from tests.test_curated_critic_fixture import page, plan_of
from tests.test_curated_editor_corpus import requires_corpus
from tests.test_curated_emitters import _programme_item

SCORE_CODES = (
    "layout.score_inactive",
    "layout.score_order",
    "layout.score_turn",
    "layout.score_loudness",
    "layout.score_loudness_unmeasured",
    "art.score_hue",
    "art.score_hue_refused",
    "critic.score_binding",
    "critic.score_binding_mismatch",
)


def _score_style() -> Style:
    style = load_style()
    assert style.score is not None
    return style


def _placement(item_id: str, *, px_w: int, px_h: int) -> Placement:
    item = facts(item_id, minutes=8, picture=True)
    picture = picture_of(item).model_copy(update={"px_w": px_w, "px_h": px_h})
    return Placement(
        item=item.model_copy(update={"picture": picture}),
        mode="full",
        weight=7,
        reasons=(),
        net_weight=7,
    )


def test_art_capacity_is_one_fact_and_the_lead_reads_it() -> None:
    """S1: equal editor weight cannot hide an honest picture's affordance."""
    assert art_capacity(None) == 1.0
    assert art_capacity(_placement("small", px_w=640, px_h=637).item.picture) == pytest.approx(0.75)
    assert art_capacity(_placement("large", px_w=3000, px_h=2250).item.picture) == 1.0

    choices = eligible_leads(
        [_placement("small", px_w=640, px_h=637), _placement("large", px_w=3000, px_h=2250)]
    )
    assert choices[0].item_id == "large"
    reason = choices[0].reason
    assert reason.code == "editor.lead_eligible"
    assert float(reason.params["score"]) == pytest.approx(
        float(reason.params["worth"]) * float(reason.params["art_capacity"])
    )


def test_no_picture_still_leads_with_a_typographic_capacity() -> None:
    """S1 positive control: a no-art day is not dropped for lacking art."""
    plain = Placement(
        item=facts("type-only", minutes=9), mode="full", weight=5, reasons=(), net_weight=5
    )
    choices = eligible_leads([plain])
    assert choices[0].item_id == "type-only"
    assert choices[0].reason.params["art_capacity"] == 1.0


def test_predicted_reading_names_unmeasured_pictures_and_the_desk_order() -> None:
    """S2/S3: one predicted reading, no zero for an unmeasured picture."""
    style = _score_style()
    plan = edit(
        edition(
            facts("a", words=900),
            facts("b", words=100),
            source_desks={"src1": "news"},
        )
    )
    score = predict(
        plan, {one.item_id: one for one in (facts("a", words=900), facts("b", words=100))}, style
    )
    assert score.desk_order == tuple(desk.desk_id for desk in plan.desks)
    assert score.predicted.source == "predicted"
    assert score.predicted.loudness
    assert any(one.value > 0 for one in score.predicted.loudness)
    assert any(reason.code == "layout.score_loudness_unmeasured" for reason in score.reasons)


def test_candidates_are_bounded_one_turn_at_a_time_and_follow_the_reader() -> None:
    """S3/S7: a fourth desk joins by data, and the cap never becomes a product."""
    style = _score_style()
    plan = edit(edition(facts("a"), facts("b"), source_desks={"src1": "news"}))
    extra = DeskPlan(
        desk_id="film",
        name="Film",
        format="digest",
        item_ids=["b"],
        features=[],
        briefs=[],
        rows=["b"],
        usual_minutes=3,
        given_minutes=3,
        reasons=[Reason(kind="desk", code="desk.chosen", params={"desk": "film"})],
    )
    plan = plan.model_copy(update={"desks": [*plan.desks, extra]})
    fact_map = {item.item_id: item for item in (facts("a"), facts("b"))}
    declared = _score_style().score
    assert declared is not None
    spec = declared.model_copy(
        update={"desk_options": {**declared.desk_options, "film": ("digest_band",)}}
    )
    shaped = style.model_copy(update={"score": spec})

    scores = candidates(plan, fact_map, shaped, cap=2)
    assert len(scores) <= 3
    assert all(one.desk_order[-1] == "film" for one in scores)
    assert all(len(one.page_sequence) == 1 for one in scores[1:])

    arrangement_maps = search.candidates(plan, shaped)
    assert all("film" in one for one in arrangement_maps)


def test_a_programme_fixture_places_a_watching_peak_without_a_watching_branch() -> None:
    """Rig3 programme shape: a peak is legal on Watching from facts, not a desk branch.

    No reel day carries AniList `next[]` programme rows, so this explicit fixture is the
    proof. The form lane draws the peak; Score only places and explains it.
    """
    items = [_programme_item("ep-1", 1, 9), _programme_item("ep-2", 2, 9)]
    day = edition(
        *items,
        source_desks={"src1": "watching"},
        favourites=([items[0].creator.creator_id], []),
    )
    style = _score_style()
    plan = edit(day, cut_rule=style.body_cut, style=style)
    fact_map = {item.item_id: item for item in day.pool}
    assert plan.art.route is not None and plan.art.route.route_id == "anime.grid"
    score = predict(plan, fact_map, style)
    at = score.desk_order.index("watching")
    assert score.predicted.loudness[at].value > 0
    assert score.predicted.peaks >= 1
    assert style.score is not None
    assert any(
        one.page_sequence == ("watching_plate",)
        for one in candidates(plan, fact_map, style, cap=style.score.candidate_cap)
    )


def test_two_desk_turns_cover_every_adjacent_section_pair() -> None:
    """Style data names both desks of each pair and keeps both rows reachable."""
    spec = _score_style().score
    assert spec is not None
    pairs = list(pairwise(spec.order_hint))
    ids = [one.id for one in spec.turns]
    for source, destination in pairs:
        row = next(
            (one for one in spec.turns if one.id == f"{source}_to_{destination}"),
            None,
        )
        assert row is not None, f"no style turn for {source} -> {destination}"
        assert row.at_desk == destination
        assert source in row.options and destination in row.options
    # The pair rows go first: candidate_cap is a style value, not a Python rule.
    assert ids[: len(pairs)] == [f"{a}_to_{b}" for a, b in pairs]
    # Raise the style cap when rows are added: an old single-desk turn still wins
    # where it is the honest choice (the programme fixture below is that case).
    assert spec.candidate_cap >= len(spec.turns)


def test_score_axis_uses_the_one_sequence_slot() -> None:
    """S5: the adapter consumes the existing sequence key; it creates no rank."""
    style = _score_style()
    axes = [one for one in style.judge_axes if one.name == "score"]
    assert len(axes) == 1
    axis = axes[0]
    assert axis.slot == search.SEQUENCE
    assert axis.domain == "score"
    incumbent = (1, 0, 1, 1, 0, 0, 0, 0, 0, 0, -0.2)
    improved = (1, 0, 1, 1, 0, 0, 0, 0, 0, 0, -0.1)
    assert search.accepts(incumbent, improved, slot=axis.slot)
    assert not search.accepts(incumbent, incumbent, slot=axis.slot)


def test_binding_detects_a_stale_identity_and_a_failed_predicate(monkeypatch) -> None:
    """S4: change one side at a time; each mismatch is a reason, not an old record."""
    score = EditionScore(
        desk_order=("news",),
        page_sequence=(),
        alcove=_alcove(),
        day_hue=None,
        predicted=ContourReading(
            source="predicted",
            loudness=(Loudness(source="predicted", at=0, value=0.5, basis=()),),
            peaks=0,
            repeats=0,
            flatness=0.0,
            cost=0.0,
        ),
        turns=(),
        reasons=(),
        binding="the-winner",
        peak_budget=2,
    )
    paper = plan_of([page(1)])
    monkeypatch.setattr(sequence, "measure", lambda _: (0.0, 1, 0, 0.2, (0.2, 0.8, 0.1), 3))
    bound = sequence.bind(score, paper, "the-winner")
    assert bound.measured is not None and bound.measured.peaks == 1
    assert any(one.code == "critic.score_binding" for one in bound.reasons)

    stale = sequence.bind(score, paper, "another-paper")
    assert stale.measured is None
    assert any(one.code == "critic.score_binding_mismatch" for one in stale.reasons)

    # Peaks are earned, not capped: an over-budget peak is a cost, not a refusal.
    earned = score.model_copy(update={"peak_budget": 0})
    assert sequence.bind(earned, paper, "the-winner").measured is not None

    # Adjacency is the one hard contour rule: two loud spreads touch, so refuse.
    monkeypatch.setattr(sequence, "measure", lambda _: (0.0, 1, 0, 0.2, (0.9, 0.8, 0.1), 3))
    adjacent = sequence.bind(score, paper, "the-winner")
    assert adjacent.measured is None
    assert any(one.code == "critic.score_binding_mismatch" for one in adjacent.reasons)


def _alcove():
    from app.curated.contracts.score import AlcoveRule

    return AlcoveRule(
        item_id="a",
        worth=1.0,
        art_capacity=1.0,
        treatment="collide",
        quiet_share=None,
        reason=Reason(kind="editor", code="editor.lead_eligible", params={}),
    )


def test_reason_codes_have_sentences_and_a_schema_row() -> None:
    """S6: every typed reason a reader can meet can be printed in the house style."""
    style = load_style()
    assert SCHEMA_VERSION == "12"
    assert style.schema_version == SCHEMA_VERSION
    for code in SCORE_CODES:
        assert code in style.reason_text, code


@requires_corpus
def test_real_day_carries_one_bound_ledger_and_typed_numbers() -> None:
    """S6: the paper the reader gets carries the record the Numbers page reads."""
    from app.curated.dev.review import one_day_edition
    from app.curated.flow.numbers_facts import numbers_facts
    from app.services.curated_compose import compose_plans

    day = one_day_edition("watching-2026-11-15", desks=True)
    style = _score_style()
    plans = compose_plans(style=style, editorial=day.plan, facts={i.item_id: i for i in day.pool})
    paper = plans.lead_frame
    assert paper.score is not None
    assert paper.score.measured is not None
    assert paper.score.binding
    rows = numbers_facts(style, paper, plans.editorial, printed=True)
    assert rows.contour
    assert all(row.bound for row in rows.contour)
    assert rows.minutes and all(row.bound for row in rows.minutes)
    # A ledger with no key for a printed figure must not yield an authorised row.
    assert paper.ledger is not None
    stripped = paper.model_copy(update={"ledger": paper.ledger.model_copy(update={"numbers": {}})})
    assert not numbers_facts(style, stripped, plans.editorial, printed=True).minutes
