"""Contract-derived semantic helpers and synthetic nights, proved on mutations."""

from __future__ import annotations

from pathlib import Path

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import AlsoLine
from app.curated.contracts.form_grammar import CAPABILITY_CODES
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.quote_display import QuoteDisplay
from app.curated.critic.printed_policy import group_of
from tests.curated_fixture.semantic import (
    SlackMismatch,
    duplicate_primary_homes,
    has_reason,
    observe,
    observed_scopes,
    observed_targets,
    open_target_problems,
    page_identities,
    reason_codes,
    reasons_matching,
    reference_problems,
    slack_mismatches,
)
from tests.curated_fixture.synthetic import (
    SCENES,
    desk_night,
    phone_night,
    quiet_night,
    synthetic_night,
)

KNOWN_SLACK_MISMATCHES: dict[str, tuple[SlackMismatch, ...]] = {
    "desk": (),
    "media": (),
    "quiet": (SlackMismatch(page="news#2", page_n=3, recorded_px=0, measured_px=48),),
    "phone": (
        SlackMismatch(page="body#1", page_n=4, recorded_px=427, measured_px=469),
        SlackMismatch(page="news#2", page_n=5, recorded_px=505, measured_px=547),
        SlackMismatch(page="listening#1", page_n=7, recorded_px=647, measured_px=689),
        SlackMismatch(page="body#2", page_n=8, recorded_px=54, measured_px=96),
        SlackMismatch(page="colophon#1", page_n=9, recorded_px=21, measured_px=63),
        SlackMismatch(page="colophon#2", page_n=10, recorded_px=41, measured_px=83),
    ),
}


def _shifted(plan: PagePlan) -> PagePlan:
    extra = Page(n=1, role="body", desk="leadin", section="", slack_px=0, primitives=[], air=True)
    pages: list[Page] = []
    for index, page in enumerate([extra, *plan.pages], start=1):
        refs = {key: value + 1 for key, value in page.refs.items()}
        primitives = [
            one.model_copy(update={"page_ref": one.page_ref + 1})
            if one.page_ref is not None
            else one
            for one in page.primitives
        ]
        pages.append(page.model_copy(update={"n": index, "refs": refs, "primitives": primitives}))
    return plan.model_copy(update={"pages": pages})


def _home_page(plan: PagePlan, item_id: str) -> Page:
    for page in plan.pages:
        if item_id in page.feats or item_id in page.rids:
            return page
    raise AssertionError(f"{item_id} has no page home")


def _copy_row_primitive(plan: PagePlan, item_id: str) -> Primitive:
    for page in plan.pages:
        for primitive in page.primitives:
            groups = {"rundown", "features", "band", "preview", "pairing", "also"}
            if primitive.item_id == item_id and group_of(primitive) in groups:
                return primitive
    raise AssertionError(f"{item_id} has no printable primitive")


def _duplicate_on_deskless_page(plan: PagePlan, item_id: str) -> PagePlan:
    source = _copy_row_primitive(plan, item_id)
    target_index = next(
        index
        for index, page in enumerate(plan.pages)
        if page.desk == "" and page.role != "cover" and page.role != "contents"
    )
    pages = list(plan.pages)
    page = pages[target_index]
    pages[target_index] = page.model_copy(
        update={"primitives": [*page.primitives, source.model_copy(deep=True)]}
    )
    return plan.model_copy(update={"pages": pages})


def _decorative_only(plan: PagePlan, item_id: str) -> PagePlan:
    home = next(
        index
        for index, page in enumerate(plan.pages)
        if item_id in page.feats or item_id in page.rids
    )
    pages: list[Page] = []
    for page in plan.pages:
        kept = [
            primitive.model_copy(update={"open_item_id": None, "page_ref": None})
            if primitive.open_item_id == item_id
            else primitive
            for primitive in page.primitives
            if primitive.item_id != item_id and primitive.picture_item_id != item_id
        ]
        feats = [one for one in page.feats if one != item_id]
        rids = [one for one in page.rids if one != item_id]
        pages.append(page.model_copy(update={"primitives": kept, "feats": feats, "rids": rids}))
    marker = (
        pages[home]
        .primitives[0]
        .model_copy(
            update={
                "type": "text",
                "role": "body",
                "item_id": item_id,
                "open_item_id": None,
                "page_ref": None,
                "group_id": "note:1",
            }
        )
    )
    pages[home] = pages[home].model_copy(update={"primitives": [*pages[home].primitives, marker]})
    return plan.model_copy(update={"pages": pages})


def _swapped_targets(plan: PagePlan, first: str, second: str) -> PagePlan:
    pages: list[Page] = []
    swapped = False
    for page in plan.pages:
        primitives: list[Primitive] = []
        for primitive in page.primitives:
            if primitive.type == "text" and primitive.item_id in (first, second):
                other = second if primitive.item_id == first else first
                primitives.append(primitive.model_copy(update={"open_item_id": other}))
                swapped = True
            else:
                primitives.append(primitive)
        pages.append(page.model_copy(update={"primitives": primitives}))
    assert swapped
    return plan.model_copy(update={"pages": pages})


def _hidden_band_leak(plan: PagePlan, item_id: str) -> PagePlan:
    pages: list[Page] = []
    moved: Primitive | None = None
    for page in plan.pages:
        kept: list[Primitive] = []
        for primitive in page.primitives:
            if primitive.item_id == item_id:
                moved = primitive
            else:
                kept.append(primitive)
        rids = [one for one in page.rids if one != item_id]
        pages.append(page.model_copy(update={"primitives": kept, "rids": rids}))
    assert moved is not None
    band = moved.model_copy(update={"group_id": "band:leak"})
    body_index = next(index for index, page in enumerate(pages) if page.section == "briefing")
    pages[body_index] = pages[body_index].model_copy(
        update={"primitives": [*pages[body_index].primitives, band]}
    )
    return plan.model_copy(update={"pages": pages})


def test_synthetic_nights_compose_all_scenes_without_private_corpus(
    monkeypatch,
) -> None:
    """Recorded-slack discrepancies are exact and named, not hidden behind a tuple check."""
    from app.curated.probes import review

    monkeypatch.setattr(review, "CORPUS", Path("/nonexistent/tdt-corpus"))
    monkeypatch.setattr(review, "REFETCHED", Path("/nonexistent/tdt-refetched"))
    assert set(KNOWN_SLACK_MISMATCHES) == set(SCENES)
    for scene in SCENES:
        night = synthetic_night(scene)
        assert night.page_plan.pages
        assert night.page_plan.frame_id == night.frame_id
        assert night.facts
        assert slack_mismatches(night.page_plan, night.style) == KNOWN_SLACK_MISMATCHES[scene]
        observation = observe(night.page_plan, night.facts)
        assert not duplicate_primary_homes(observation)
        assert not reference_problems(night.page_plan, night.facts)
        assert not open_target_problems(night.page_plan)
        assert all(one.version_id for one in observation.homes)


def test_phone_scene_reuses_desk_material_in_the_phone_frame() -> None:
    desk = desk_night()
    phone = phone_night()
    assert desk.frame_id == "a4" and phone.frame_id == "phone"
    assert [one.item_id for one in desk.editorial.features] == [
        one.item_id for one in phone.editorial.features
    ]
    assert set(observed_scopes(observe(desk.page_plan, desk.facts))) == set(
        observed_scopes(observe(phone.page_plan, phone.facts))
    )
    assert len(phone.page_plan.pages) > len(desk.page_plan.pages)


def test_media_and_quiet_nights_expose_their_own_material() -> None:
    media = synthetic_night("media")
    quiet = quiet_night()
    assert {media.facts[one].kind for one in media.facts} == {
        "video",
        "episode",
        "album",
        "podcast",
    }
    assert {quiet.facts[one].kind for one in quiet.facts} == {"article"}
    assert (
        any(home.kind == "more" for home in observe(media.page_plan, media.facts).homes)
        or len(media.page_plan.pages) > 1
    )


def test_page_number_shift_stays_green_and_keeps_desk_identities() -> None:
    night = desk_night()
    before = observe(night.page_plan, night.facts)
    shifted = _shifted(night.page_plan)
    after = observe(shifted, night.facts)
    assert [one.page for one in before.homes] == [one.page for one in after.homes]
    assert observed_scopes(before) == observed_scopes(after)
    assert [one.page_n for one in before.homes if one.primary] != [
        one.page_n for one in after.homes if one.primary
    ]
    assert page_identities(shifted).keys() == {*page_identities(night.page_plan).keys(), "leadin#1"}
    assert not duplicate_primary_homes(after)
    assert not reference_problems(shifted, night.facts)
    assert not slack_mismatches(shifted, night.style)


def test_a_real_destination_change_reds_the_same_helpers() -> None:
    night = desk_night()
    baseline = observed_scopes(observe(night.page_plan, night.facts))
    leaked = _hidden_band_leak(night.page_plan, "desk-a6")
    changed = observed_scopes(observe(leaked, night.facts))
    assert baseline["desk-a6"] == frozenset({"more"})
    assert changed["desk-a6"] == frozenset({"body"})
    assert changed != baseline


def test_duplicate_masked_by_a_deskless_home_is_rejected() -> None:
    night = desk_night()
    mutated = _duplicate_on_deskless_page(night.page_plan, "desk-a1")
    observation = observe(mutated, night.facts)
    assert duplicate_primary_homes(observation) == ("desk-a1",)
    homes = [one for one in observation.homes if one.item_id == "desk-a1" and one.primary]
    assert len(homes) == 2
    assert any(one.desk == "" for one in homes)


def test_a_decorative_only_id_is_not_a_home() -> None:
    night = desk_night()
    mutated = _decorative_only(night.page_plan, "desk-a1")
    observation = observe(mutated, night.facts)
    assert not [one for one in observation.homes if one.item_id == "desk-a1"]
    assert any(one.item_id == "desk-a1" for one in observation.decorative)
    assert "desk-a1" not in observed_scopes(observation)
    assert any("desk-a1" in problem for problem in reference_problems(mutated, night.facts))


def test_swapped_same_url_targets_are_distinguished_by_identity() -> None:
    night = desk_night()
    facts = night.facts
    assert facts["desk-a4"].url == facts["desk-a5"].url
    before = {
        one.source_item_id: one
        for one in observed_targets(night.page_plan, facts)
        if one.source_item_id in {"desk-a4", "desk-a5"}
    }
    assert before["desk-a4"].item_id == "desk-a4"
    assert before["desk-a5"].item_id == "desk-a5"
    swapped = _swapped_targets(night.page_plan, "desk-a4", "desk-a5")
    after = {
        one.source_item_id: one
        for one in observed_targets(swapped, facts)
        if one.source_item_id in {"desk-a4", "desk-a5"}
    }
    assert after["desk-a4"].item_id == "desk-a5"
    assert after["desk-a5"].item_id == "desk-a4"
    assert after["desk-a4"].url == after["desk-a5"].url
    problems = open_target_problems(swapped)
    assert len(problems) >= 2
    assert any("desk-a4" in problem and "desk-a5" in problem for problem in problems)
    assert any("desk-a5" in problem and "desk-a4" in problem for problem in problems)


def test_hidden_band_leak_is_rejected_while_body_stays_green() -> None:
    night = desk_night()
    leaked = _hidden_band_leak(night.page_plan, "desk-a6")
    observation = observe(leaked, night.facts)
    ones = [one for one in observation.homes if one.item_id == "desk-a6" and one.primary]
    assert [one.kind for one in ones] == ["band"]
    scopes = observed_scopes(observation)
    allowed = {"more"}
    assert scopes["desk-a6"] == frozenset({"body"})
    assert not scopes["desk-a6"] <= allowed


def test_reason_helpers_read_structured_reasons_from_both_plans() -> None:
    night = desk_night()
    assert "route.desk" in reason_codes(night.editorial)
    assert has_reason(night.editorial, code="route.desk")
    assert reasons_matching(night.editorial, kind="desk")
    assert reasons_matching(night.editorial, params={"desk": "news"})
    for reason in reasons_matching(night.editorial):
        assert reason.kind and reason.code and isinstance(reason.params, dict)
    page_reasons = reasons_matching(night.page_plan, params={"desk": "news"})
    assert all(reason.kind and reason.code for reason in page_reasons)


def test_reason_helpers_include_nested_editorial_and_page_plan_reasons() -> None:
    night = desk_night()
    expected = {"route.selected", "route.rung", "cut.full", *CAPABILITY_CODES}
    assert expected <= set(reason_codes(night.editorial))
    assert has_reason(night.editorial, code="route.rung")
    assert has_reason(night.editorial, code="art.form_palette")
    assert reasons_matching(night.editorial, code="cut.full")
    assert {
        "art.rendition",
        "editor.lead_eligible",
        "layout.score_order",
    } <= set(reason_codes(night.page_plan))
    assert reasons_matching(night.editorial, code="no.such.code") == ()


def test_reason_helpers_include_also_and_quotes_contract_reasons() -> None:
    night = desk_night()
    also_reason = Reason(kind="desk", code="also.joined", params={"item": "desk-a3"})
    quote_reason = Reason(kind="art", code="art.quotes_displayed", params={"quotes_displayed": 2})
    features = list(night.editorial.features)
    features[0] = features[0].model_copy(
        update={
            "also": [
                AlsoLine(
                    item_id="desk-a3",
                    headline="Ferry repairs finish early",
                    source="Harbour Notes",
                    reason=also_reason,
                )
            ],
            "quotes": QuoteDisplay(quotes=2, shown=1, inline=(1,), reason=quote_reason),
        }
    )
    editorial = night.editorial.model_copy(update={"features": features})
    assert reasons_matching(editorial, code="also.joined") == (also_reason,)
    assert reasons_matching(editorial, code="art.quotes_displayed") == (quote_reason,)
    assert reasons_matching(editorial, params={"item": "desk-a3"}) == (also_reason,)
    assert reasons_matching(editorial, params={"item": "desk-missing"}) == ()
