"""J2 emitters: one admissible set per axis, with a typed reason on every choice.

The tests name the data they use. The cover case cuts a captured watching day; the
form and lead cases use fixtures whose facts state the predicate the producer needs.
No drawing or browser is involved: an emitter states what the judge may choose from.
"""

from __future__ import annotations

import copy

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry
from app.curated.contracts.form_route import FormRoute
from app.curated.editor.select import select
from app.curated.editor.signals import pool_cadence
from app.curated.probes.review import real_day_plans
from app.curated.styles import load_style
from tests.curated_editor_fixtures import WHEN, edition, facts, house_bids
from tests.curated_form_fixtures import ROUTE

MATCH_CODES = {
    "quiet",
    "video_lead",
    "sections",
    "briefing",
    "picture_lead",
    "type_only",
}


def _emitters():
    """Local imports keep a missing emitter a failed test, not a collection error."""
    try:
        from app.curated.editor.edition_plan import make_plan_set
        from app.curated.editor.order import eligible_leads
        from app.curated.editor.route import select_routes
        from app.curated.flow.furniture.covers import covers_for
    except ImportError as error:
        pytest.fail(f"the J2 emitter functions are absent: {error}")
    return eligible_leads, make_plan_set, select_routes, covers_for


def _named_day(wanted: str):
    """One captured day: its legacy plan and its facts, never a mix of days."""
    for name, plan, pool in real_day_plans():
        if name == wanted:
            return plan, pool
    pytest.skip(f"the private capture {wanted} is not present")


def _watching_day():
    """The captured watching day whose lead is a video."""
    return _named_day("watching-2026-11-15")


def _programme_item(item_id: str, episode: int, minutes: int):
    """One stated episode: a programme shape with a typed entry the form rules can read."""
    item = facts(
        item_id,
        kind="episode",
        minutes=minutes,
        series="Harbour",
        series_id="harbour",
        episode=episode,
        source="src1",
    )
    entry = Entry(
        entry_id=f"{item_id}-entry",
        series="Harbour",
        series_id="harbour",
        episode=episode,
        airs_at=WHEN,
    )
    return item.model_copy(update={"shape": "programme", "entries": (entry,)})


def _two_route_style():
    """The house style plus a second admissible route with its own form and rung."""
    style = load_style()
    document = copy.deepcopy(ROUTE)
    document["route_id"] = "anime.alt"
    document["form"] = "anime.alt"
    document["rungs"] = [
        {
            "min_entries": 1,
            "max_entries": None,
            "form": "anime.alt",
            "floor_px": {"band": 170, "title": 18},
            "band_sort": ["entry.airs_at"],
        }
    ]
    alternate = FormRoute.model_validate(document)
    return style.model_copy(update={"form_routes": (*style.form_routes, alternate)})


def test_every_admissible_form_is_emitted_with_two_route_reasons() -> None:
    """F1 at the emitter: two validated routes pass, each with route and rung reasons."""
    _, _, select_routes, _ = _emitters()
    items = [_programme_item("ep-1", 1, 9), _programme_item("ep-2", 2, 9)]
    entries = tuple(entry for item in items for entry in item.entries)
    decisions = select_routes(
        items,
        entries,
        style=_two_route_style(),
        desk_ids=load_style().desk_ids(),
        desks={"anime"},
    )
    assert [decision.route.route_id for decision in decisions] == ["anime.grid", "anime.alt"]
    for decision in decisions:
        assert [reason.code for reason in decision.selection.reasons] == [
            "route.selected",
            "route.rung",
        ]
        assert decision.selection.reasons[0].params["route_id"] == decision.route.route_id


def test_a_real_video_day_emits_every_cover_it_can_draw() -> None:
    """F3 at the emitter: the captured day can draw more than its first cover."""
    _, _, _, covers_for = _emitters()
    plan, pool = _watching_day()
    choices = covers_for(plan, {item.item_id: item for item in pool}, None, load_style())
    assert len(choices) > 1, "the cover judge has no set to rank"
    assert {choice.layout.name for choice in choices} >= {"video-lead", "type-only"}
    for choice in choices:
        reason = choice.reason
        assert reason.code == "layout.cover_admissible"
        assert reason.kind == "layout"
        assert set(reason.params) == {"name", "family", "match"}
        assert reason.params["name"] == choice.layout.name
        assert reason.params["family"] in {"cover", "full", "type", "split"}
        assert reason.params["match"] in MATCH_CODES


def test_a_narrow_family_emits_only_its_own_admissible_covers() -> None:
    """When a `full` Look can draw a video, it does not offer the house's quiet cover."""
    _, _, _, covers_for = _emitters()
    plan, pool = _watching_day()
    choices = covers_for(plan, {item.item_id: item for item in pool}, "full", load_style())
    assert [choice.layout.name for choice in choices] == ["video-lead"]
    assert choices[0].reason.params["family"] == "full"


def test_a_narrow_family_falls_back_to_the_days_own_covers() -> None:
    """A `full` Look on a day it cannot draw offers the house covers, with that family named.

    D36's ruling moved the other half of this fixture: on heavy-14 the lead picture passes
    its floor, so the picture leads (the next test). The fallback still answers a day whose
    lead states no still.
    """
    _, _, _, covers_for = _emitters()
    plan, pool = _named_day("live-2026-11-16")
    choices = covers_for(plan, {item.item_id: item for item in pool}, "full", load_style())
    assert next(choice.layout.name for choice in choices) == "briefing"
    assert {choice.reason.params["family"] for choice in choices} == {"cover"}


def test_the_cover_axis_offers_only_the_cover_the_rank_chose() -> None:
    """D36 and set 21 §3b: the editor's rank binds the printed cover.

    The chooser ranks every admissible cover; the fit search was free to print a weaker one
    for a cheaper page, which is how 11-30 and 12-01 named the picture lead and printed the
    contents cover. The axis now offers the strongest admissible cover alone, so the day cannot
    be demoted to a lesser cover by the search: a cover that cannot fit still falls back inside
    its own family (its type steps, its compact block). With the fit law landed (d9da2049) this
    changes no page of the four real nights -- page one is byte-identical -- and it makes the
    rank the answer rather than the search's preference.
    """
    from dataclasses import replace as dataclass_replace

    from app.curated.contracts.style import AxisSpec
    from app.curated.flow.axes import _source
    from app.curated.flow.choices import Candidate

    style = load_style()
    plan, pool = _named_day("quiet-2026-11-10")
    facts = {item.item_id: item for item in pool}
    axis = AxisSpec(name="cover", source="cover_layout", reader="cover", slot=9)
    offered = _source(
        axis,
        variants=(),
        incumbent=Candidate({}, {}, {}, plan),
        facts=facts,
        style=style,
    )
    assert len(offered) <= 1, [one.cover for one in offered]
    _, _, _, covers_for = _emitters()
    ranked = covers_for(plan, facts, None, style)[0].layout.name
    assert [one.cover for one in offered] == [ranked]
    # A plan whose cover the incumbent already states offers no trial at all.
    settled = dataclass_replace(Candidate({}, {}, {}, plan), cover=ranked)
    assert _source(axis, variants=(), incumbent=settled, facts=facts, style=style) == ()


def test_a_picture_that_passes_its_floor_takes_the_cover_from_the_briefing() -> None:
    """D36/ruling 2: heavy-14 admits both covers; the lead picture wins and says so."""
    _, _, _, covers_for = _emitters()
    plan, pool = _named_day("heavy-2026-11-14")
    choices = covers_for(plan, {item.item_id: item for item in pool}, "cover", load_style())
    assert next(choice.layout.name for choice in choices) == "picture-lead"
    assert choices[0].reason.params["family"] == "cover"


def test_the_cover_precedence_is_a_row_so_the_picture_lead_outranks_the_briefing() -> None:
    """Ruling 2: the rank is a row. Give the briefing the higher rank and it takes the cover.

    The heavy day admits the briefing (11 briefs) and the picture lead (its own strong
    still). The data ranks picture-lead above briefing, so the picture leads. Swap the two
    numbers and the same plan chooses the briefing: the number decides, never the code's
    order or the JSON document's.
    """
    _, _, _, covers_for = _emitters()
    style = load_style()
    plan, pool = _named_day("heavy-2026-11-14")
    facts = {item.item_id: item for item in pool}
    assert covers_for(plan, facts, "cover", style)[0].layout.name == "picture-lead"
    swapped = style.model_copy(
        update={
            "cover_families": tuple(
                one.model_copy(update={"precedence": 100}) if one.family_id == "briefing" else one
                for one in style.cover_families
            )
        }
    )
    assert covers_for(plan, facts, "cover", swapped)[0].layout.name == "briefing"


def test_a_short_feature_from_any_section_is_eligible_with_its_weight() -> None:
    """F5: the four-minute floor is gone; the reason states the weight that won."""
    eligible_leads, _, _, _ = _emitters()
    short = facts("short", minutes=3, words=200, ways=2, source="src-short", creator="Bea")
    long = facts("long", minutes=9, words=600, ways=1, source="src-long", creator="Ana")
    day = edition(short, long, favourites=([short.creator.creator_id], []))
    placements = select(day, cadence=pool_cadence(day.pool), cut_rule=HOUSE_RULE, bids=house_bids())
    choices = eligible_leads(placements)
    assert next(choice.item_id for choice in choices) == "short"
    reason = next(choice.reason for choice in choices if choice.item_id == "short")
    assert reason.code == "editor.lead_eligible"
    # ADR-0109 binds the alcove choice to art affordance; the score is read, not guessed.
    assert set(reason.params) == {
        "item",
        "rule",
        "weight",
        "minutes",
        "worth",
        "art_capacity",
        "score",
    }
    assert reason.params["item"] == "short"
    assert reason.params["minutes"] == 3
    weight = reason.params["weight"]
    assert isinstance(weight, int) and weight > 0


def test_the_plan_set_emits_one_variant_per_form_and_lead() -> None:
    """Each new axis rebuilds a whole plan; every variant carries its lead reason."""
    _, make_plan_set, _, _ = _emitters()
    items = [_programme_item("ep-1", 1, 2), _programme_item("ep-2", 2, 9)]
    day = edition(
        *items,
        source_desks={"src1": "anime"},
        favourites=([items[0].creator.creator_id], []),
    )
    chosen = make_plan_set(
        day,
        cut_rule=HOUSE_RULE,
        style=_two_route_style(),
    )
    axes = {variant.axis for variant in chosen.variants}
    assert {"incumbent", "form", "lead"} <= axes
    for variant in chosen.variants:
        assert variant.reason.kind in {"editor", "layout"}
        assert variant.lead_reason.code == "editor.lead_eligible"
        assert set(variant.lead_reason.params) == {
            "item",
            "rule",
            "weight",
            "minutes",
            "worth",
            "art_capacity",
            "score",
        }
    forms = [
        variant.plan.art.route.route_id
        for variant in chosen.variants
        if variant.axis == "form" and variant.plan.art.route is not None
    ]
    assert "anime.alt" in forms
