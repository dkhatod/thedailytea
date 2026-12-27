"""Wave 1 coverage-first audition, neutral-fit decoration and refusal behavior."""

from __future__ import annotations

from app.curated.contracts.procedural_section import (
    SectionObligation,
    SectionRequirement,
    reason,
)
from app.curated.flow import section_engine
from app.curated.flow.section_engine import compose_section
from tests.curated_procedural_coverage_fixtures import (
    COMPACT19_BAND_NONCOL,
    COMPACT19_PLATE_NONCOL,
    GAP10_SEED25_NONCOL,
    GAP10_SEED27_NONCOL,
    GAP39_SEED25_NONCOL,
    GAP39_SEED27_NONCOL,
    NEUTRAL_GAP39_NONCOL,
    NIGHT,
    RECORD,
    assert_no_contradictory_reasons,
    assert_plan_bounds,
    block_footprints,
    clone_contract,
    clone_input,
    emit_offer_errors,
    emitted_ids,
    loaded,
    noncolophon_silhouette_sha,
    noncolophon_text,
    ordered_blocks,
    reason_params,
    reasons_with,
    source_primitives,
)


def test_pair_s_gap39_matches_neutral_membership_and_gap_controls_unchanged() -> None:
    _, contract, preview, style = loaded(RECORD)
    gap39 = clone_contract(contract, gap=39)
    neutral = clone_contract(contract, gap=39, jitter=0)
    seed25 = preview.input.model_copy(update={"seed": 20261225})
    seed27 = preview.input.model_copy(update={"seed": 20261227})
    left = compose_section(style, gap39, seed25, "a4", page_id="record_room")
    right = compose_section(style, gap39, seed27, "a4", page_id="record_room")
    left_neutral = compose_section(style, neutral, seed25, "a4", page_id="record_room")
    right_neutral = compose_section(style, neutral, seed27, "a4", page_id="record_room")
    neutral_membership = ("release_blonde",)
    for result in (left, right):
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert result.form == "plate_hero"
        assert result.dropped == ("image_rainbows", "events_listening")
        assert tuple(ordered_blocks(page)) == neutral_membership
        assert tuple(emitted_ids(page)) == neutral_membership
        assert source_primitives(page, "events_listening") == []
        assert not any(
            "Representative programme fixture" in line.text
            for primitive in page.primitives
            for line in primitive.lines
        )
        assert reasons_with(result, "seed_applied")
        assert_plan_bounds(result, style, "a4")
        assert_no_contradictory_reasons(result)
        for offer in preview.input.sources:
            assert emit_offer_errors(result, offer) == []
    for result in (left_neutral, right_neutral):
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert tuple(ordered_blocks(page)) == neutral_membership
        assert tuple(emitted_ids(page)) == neutral_membership
        assert not reasons_with(result, "seed_applied")
        assert noncolophon_silhouette_sha(page) == NEUTRAL_GAP39_NONCOL
        picture = next(one for one in page.primitives if one.type == "picture")
        assert [picture.x_px, picture.y_px, picture.w_px, picture.h_px] == [
            74,
            127,
            258,
            258,
        ]
    assert left.plan is not None and right.plan is not None
    assert left_neutral.plan is not None
    assert noncolophon_text(left.plan.pages[0]) == noncolophon_text(right.plan.pages[0])
    assert noncolophon_text(left.plan.pages[0]) == noncolophon_text(left_neutral.plan.pages[0])
    assert noncolophon_silhouette_sha(left.plan.pages[0]) == GAP39_SEED25_NONCOL
    assert noncolophon_silhouette_sha(right.plan.pages[0]) == GAP39_SEED27_NONCOL
    left_picture = next(one for one in left.plan.pages[0].primitives if one.type == "picture")
    right_picture = next(one for one in right.plan.pages[0].primitives if one.type == "picture")
    assert [left_picture.x_px, left_picture.y_px, left_picture.w_px, left_picture.h_px] == [
        74,
        127,
        257,
        257,
    ]
    assert [right_picture.x_px, right_picture.y_px, right_picture.w_px, right_picture.h_px] == [
        80,
        127,
        254,
        254,
    ]
    repeat = compose_section(style, gap39, seed27, "a4", page_id="record_room")
    assert repeat.plan is not None and right.plan is not None
    assert repeat.plan.model_dump_json() == right.plan.model_dump_json()

    gap10 = clone_contract(contract, gap=10)
    gap41 = clone_contract(contract, gap=41)
    gap10_left = compose_section(style, gap10, seed25, "a4", page_id="record_room")
    gap10_right = compose_section(style, gap10, seed27, "a4", page_id="record_room")
    gap41_left = compose_section(style, gap41, seed25, "a4", page_id="record_room")
    gap41_right = compose_section(style, gap41, seed27, "a4", page_id="record_room")
    for result, expected_hash in (
        (gap10_left, GAP10_SEED25_NONCOL),
        (gap10_right, GAP10_SEED27_NONCOL),
        (gap41_left, GAP39_SEED25_NONCOL),
        (gap41_right, GAP39_SEED27_NONCOL),
    ):
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert result.form == "plate_hero"
        assert noncolophon_silhouette_sha(page) == expected_hash
        assert_plan_bounds(result, style, "a4")
        for offer in preview.input.sources:
            assert emit_offer_errors(result, offer) == []
    for result in (gap10_left, gap10_right):
        assert result.dropped == ("image_rainbows",)
        assert result.plan is not None
        assert tuple(ordered_blocks(result.plan.pages[0])) == (
            "release_blonde",
            "events_listening",
        )
        assert len(source_primitives(result.plan.pages[0], "events_listening")) == 12
        assert not reasons_with(result, "form_preference_yielded")
    for result in (gap41_left, gap41_right):
        assert result.dropped == ("image_rainbows", "events_listening")
        assert result.plan is not None
        assert tuple(ordered_blocks(result.plan.pages[0])) == ("release_blonde",)
        assert not reasons_with(result, "form_preference_yielded")


def test_pair_f_compact_default_auditions_band_across_forms_and_respects_single_form() -> None:
    _, contract, preview, style = loaded(RECORD)
    compact = clone_contract(contract, gap=42, band=0.19)
    default = compose_section(style, compact, preview.input, "a4", page_id="record_room")
    assert not default.refused and default.plan is not None
    page = default.plan.pages[0]
    assert default.form == "band_hero"
    assert default.dropped == ("image_rainbows",)
    assert tuple(ordered_blocks(page)) == ("release_blonde", "events_listening")
    assert len(source_primitives(page, "release_blonde")) == 8
    events = source_primitives(page, "events_listening")
    assert len(events) == 12
    assert page.slack_px == 82
    assert noncolophon_silhouette_sha(page) == COMPACT19_BAND_NONCOL
    assert block_footprints(page) == {
        "block:events_listening": [74, 678, 720, 805],
        "block:release_blonde": [74, 127, 720, 636],
        "section:record_room:colophon": [74, 847, 720, 937],
        "section:record_room:header": [74, 107, 720, 121],
    }
    picture = next(one for one in page.primitives if one.type == "picture")
    assert [picture.x_px, picture.y_px, picture.w_px, picture.h_px] == [75, 127, 168, 168]
    for offer in preview.input.sources:
        assert emit_offer_errors(default, offer) == []
    yields = reasons_with(default, "form_preference_yielded")
    assert len(yields) == 1
    params = dict(yields[0].params)
    assert params["knob"] == "emphasis_forms.image_first"
    assert params["preferred"] == "plate_hero"
    assert params["chosen"] == "band_hero"
    assert params["cause"] == "optional_coverage"
    assert params["kept_extra"] == 1
    assert int(params["over_px"]) > 0
    assert_no_contradictory_reasons(default)
    assert_plan_bounds(default, style, "a4")
    repeat = compose_section(style, compact, preview.input, "a4", page_id="record_room")
    assert repeat.plan is not None
    assert repeat.plan.model_dump_json() == default.plan.model_dump_json()

    plate_input = clone_input(preview.input, preference=("plate_hero",))
    plate_only = compose_section(style, compact, plate_input, "a4", page_id="record_room")
    assert not plate_only.refused and plate_only.plan is not None
    plate_page = plate_only.plan.pages[0]
    assert plate_only.form == "plate_hero"
    assert plate_only.dropped == ("image_rainbows", "events_listening")
    assert tuple(ordered_blocks(plate_page)) == ("release_blonde",)
    assert source_primitives(plate_page, "events_listening") == []
    assert plate_page.slack_px == 180
    assert noncolophon_silhouette_sha(plate_page) == COMPACT19_PLATE_NONCOL
    assert not reasons_with(plate_only, "form_preference_yielded")
    assert not reasons_with(plate_only, "body_truncated")

    band_input = clone_input(preview.input, preference=("band_hero",))
    band_only = compose_section(style, compact, band_input, "a4", page_id="record_room")
    assert not band_only.refused and band_only.plan is not None
    band_page = band_only.plan.pages[0]
    assert band_only.form == "band_hero"
    assert band_only.dropped == ("image_rainbows",)
    assert len(source_primitives(band_page, "events_listening")) == 12
    assert noncolophon_silhouette_sha(band_page) == COMPACT19_BAND_NONCOL
    assert not reasons_with(band_only, "form_preference_yielded")

    explicit_multi = clone_input(preview.input, preference=("plate_hero", "band_hero"))
    multi = compose_section(style, compact, explicit_multi, "a4", page_id="record_room")
    assert multi.plan is not None and multi.form == "band_hero"
    assert multi.dropped == ("image_rainbows",)
    assert len(source_primitives(multi.plan.pages[0], "events_listening")) == 12
    multi_yields = reasons_with(multi, "form_preference_yielded")
    assert len(multi_yields) == 1
    multi_params = dict(multi_yields[0].params)
    assert multi_params["knob"] == "section.input.form_preference"
    assert multi_params["preferred"] == "plate_hero"
    assert multi_params["chosen"] == "band_hero"

    standard = compose_section(style, contract, preview.input, "a4", page_id="record_room")
    assert standard.plan is not None and standard.form == "plate_hero"
    assert not reasons_with(standard, "form_preference_yielded")


def test_pair_f_required_event_protected_featured_and_impossible_fit_stay_honest() -> None:
    _, contract, preview, style = loaded(RECORD)
    compact = clone_contract(contract, gap=42, band=0.19)
    optional_image = clone_input(preview.input, optional=("image_rainbows",))
    default = compose_section(style, compact, optional_image, "a4", page_id="record_room")
    assert not default.refused and default.plan is not None
    page = default.plan.pages[0]
    assert default.form == "band_hero"
    assert default.dropped == ("image_rainbows",)
    assert len(source_primitives(page, "events_listening")) == 12
    assert tuple(ordered_blocks(page)) == ("release_blonde", "events_listening")
    yields = reasons_with(default, "form_preference_yielded")
    assert len(yields) == 1
    params = dict(yields[0].params)
    assert params["preferred"] == "plate_hero"
    assert params["chosen"] == "band_hero"
    assert params["cause"] == "page_budget"
    assert params["kept_extra"] == 0
    assert_no_contradictory_reasons(default)

    plate_input = clone_input(
        preview.input, preference=("plate_hero",), optional=("image_rainbows",)
    )
    plate_only = compose_section(style, compact, plate_input, "a4", page_id="record_room")
    assert plate_only.refused and plate_only.plan is None
    assert not reasons_with(plate_only, "form_preference_yielded")
    rejected = reason_params(plate_only, "form_rejected")
    assert rejected and all(entry["form"] == "plate_hero" for entry in rejected)
    assert all(entry["cause"] == "page_budget" for entry in rejected)
    assert all(int(entry["needed_px"]) > int(entry["room_px"]) for entry in rejected)
    no_fit = reasons_with(plate_only, "no_form_fit")
    assert len(no_fit) == 1
    assert no_fit[0].params["forms"] == 1
    assert no_fit[0].params["room_px"] == 912

    featured_optional = clone_input(
        preview.input, optional=("events_listening", "image_rainbows", "release_blonde")
    )
    protected = compose_section(style, compact, featured_optional, "a4", page_id="record_room")
    assert protected.refused and protected.plan is None
    assert any(
        entry.code == "optional_protected" and entry.params.get("source") == "release_blonde"
        for entry in protected.reasons
    )
    assert not reasons_with(protected, "form_preference_yielded")

    constraints = preview.input.constraints.model_copy(
        update={
            "optional": ("events_listening",),
            "require": (
                *preview.input.constraints.require,
                SectionRequirement(code="source_present", source="events_listening"),
            ),
        }
    )
    required_optional = preview.input.model_copy(update={"constraints": constraints})
    protected_required = compose_section(
        style, compact, required_optional, "a4", page_id="record_room"
    )
    assert protected_required.refused and protected_required.plan is None
    assert any(
        entry.code == "optional_protected" and entry.params.get("source") == "events_listening"
        for entry in protected_required.reasons
    )

    no_optional = clone_input(preview.input, optional=())
    for frame_id, room in (("a4", 912), ("phone", 724)):
        impossible = compose_section(style, compact, no_optional, frame_id, page_id="record_room")
        assert impossible.refused and impossible.plan is None
        assert not reasons_with(impossible, "form_preference_yielded")
        rejected = reason_params(impossible, "form_rejected")
        assert rejected
        assert all(entry["cause"] == "page_budget" for entry in rejected)
        assert all(int(entry["needed_px"]) > int(entry["room_px"]) for entry in rejected)
        no_fit = reasons_with(impossible, "no_form_fit")
        assert len(no_fit) == 1
        assert no_fit[0].params["forms"] == 2
        assert no_fit[0].params["room_px"] == room


def test_obligation_failure_names_its_own_cause_not_page_budget() -> None:
    _, contract, preview, style = loaded(RECORD)
    broken = contract.model_copy(
        update={
            "obligations": (
                SectionObligation(
                    code="before",
                    a="ordered_rows:credit",
                    b="ordered_rows:tracklist",
                ),
            )
        }
    )
    result = compose_section(style, broken, preview.input, "a4", page_id="record_room")
    assert result.refused and result.plan is None
    codes = [entry.code for entry in result.reasons]
    assert "obligation_violated" in codes
    assert "no_form_fit" in codes
    assert "form_rejected" not in codes
    assert not any(entry.params.get("cause") == "page_budget" for entry in result.reasons)
    assert not reasons_with(result, "form_preference_yielded")


def test_paragraph_trim_yield_names_body_coverage() -> None:
    _, contract, preview, style = loaded(NIGHT)
    wanted = preview.input.model_copy(update={"form_preference": ("plate_hero", "essay_lead")})
    result = compose_section(style, contract, wanted, "phone", page_id="night_out")
    assert not result.refused and result.plan is not None
    page = result.plan.pages[0]
    assert result.form == "essay_lead"
    assert result.dropped == ("release_blonde",)
    assert result.used_paragraphs == 1 and result.total_paragraphs == 4
    assert "article_nightout" in emitted_ids(page)
    yields = reasons_with(result, "form_preference_yielded")
    assert len(yields) == 1
    params = dict(yields[0].params)
    assert params["knob"] == "section.input.form_preference"
    assert params["preferred"] == "plate_hero"
    assert params["chosen"] == "essay_lead"
    assert params["cause"] == "body_coverage"
    assert params["kept_extra"] == 0
    truncated = reasons_with(result, "body_truncated")
    assert len(truncated) == 1
    assert truncated[0].params["kept"] == 1
    assert truncated[0].params["total"] == 4
    assert_no_contradictory_reasons(result)


def test_form_preference_yield_reason_contract_is_closed_and_documented() -> None:
    from pathlib import Path

    _, contract, preview, style = loaded(RECORD)
    compact = clone_contract(contract, gap=42, band=0.19)
    record_default = compose_section(style, compact, preview.input, "a4", page_id="record_room")
    record_required = compose_section(
        style,
        compact,
        clone_input(preview.input, optional=("image_rainbows",)),
        "a4",
        page_id="record_room",
    )
    _, night_contract, night_preview, night_style = loaded(NIGHT)
    night_wanted = night_preview.input.model_copy(
        update={"form_preference": ("plate_hero", "essay_lead")}
    )
    night_trimmed = compose_section(
        night_style, night_contract, night_wanted, "phone", page_id="night_out"
    )
    closed_params = {
        "knob",
        "preferred",
        "chosen",
        "cause",
        "over_px",
        "kept_extra",
    }
    closed_causes = {
        "optional_coverage",
        "body_coverage",
        "page_budget",
        "obligation_violated",
        "obligation_unresolved",
        "block_incomplete",
    }
    observed_causes = set()
    for result in (record_default, record_required, night_trimmed):
        yields = reasons_with(result, "form_preference_yielded")
        assert len(yields) == 1
        assert yields[0].kind == "layout"
        params = yields[0].params
        assert set(params) == closed_params
        for key in ("knob", "preferred", "chosen", "cause"):
            assert type(params[key]) is str and params[key]
        for key in ("over_px", "kept_extra"):
            assert type(params[key]) is int and params[key] >= 0
        assert params["cause"] in closed_causes
        observed_causes.add(params["cause"])
    assert observed_causes == {"optional_coverage", "page_budget", "body_coverage"}
    doc = (Path(__file__).resolve().parents[2] / "docs" / "procedural-sections.md").read_text(
        encoding="utf-8"
    )
    assert "paragraph trim is avoided" not in doc
    assert "paragraph-trim pass" in doc
    for token in sorted(closed_params | closed_causes):
        assert f"`{token}`" in doc


def test_decoration_that_cannot_fit_is_suppressed_keeping_neutral_membership(monkeypatch) -> None:
    _, contract, preview, style = loaded(RECORD)
    compact = clone_contract(contract, gap=42, band=0.19)
    original = section_engine._build_attempt

    def fail_decorated(*args, **kwargs):
        attempt, trail = original(*args, **kwargs)
        contract_arg = args[2]
        if attempt is not None and contract_arg.layout.seed_jitter_px > 0:
            return None, [
                reason(
                    "form_rejected",
                    "layout",
                    form=attempt.form,
                    cause="page_budget",
                    needed_px=9999,
                    room_px=912,
                )
            ]
        return attempt, trail

    monkeypatch.setattr(section_engine, "_build_attempt", fail_decorated)
    suppressed = compose_section(style, compact, preview.input, "a4", page_id="record_room")
    assert not suppressed.refused and suppressed.plan is not None
    page = suppressed.plan.pages[0]
    assert suppressed.form == "band_hero"
    assert suppressed.dropped == ("image_rainbows",)
    assert tuple(ordered_blocks(page)) == ("release_blonde", "events_listening")
    assert len(source_primitives(page, "events_listening")) == 12
    assert not reasons_with(suppressed, "seed_applied")
    assert len(reasons_with(suppressed, "form_preference_yielded")) == 1
    assert all(entry.params.get("needed_px") != 9999 for entry in suppressed.reasons)
    assert noncolophon_silhouette_sha(page) != COMPACT19_BAND_NONCOL
