"""Standard and 32-seed pressure oracles for Wave 1 procedural section coverage."""

from __future__ import annotations

from app.curated.flow.section_engine import compose_section
from tests.curated_procedural_coverage_fixtures import (
    NEUTRAL_GAP39_NONCOL,
    NIGHT,
    NIGHT_A4_CONTROL_NONCOL,
    NIGHT_PHONE_CONTROL_NONCOL,
    RECORD,
    RECORD_A4_CONTROL_NONCOL,
    RECORD_PHONE_CONTROL_NONCOL,
    SEEDS,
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
    reasons_with,
    source_primitives,
)


def test_standard_controls_and_pressure_keep_membership_order_and_content() -> None:
    _, record_contract, record_preview, record_style = loaded(RECORD)
    _, night_contract, night_preview, night_style = loaded(NIGHT)
    expectations = (
        (
            "record_room",
            "a4",
            RECORD_A4_CONTROL_NONCOL,
            61,
            "plate_hero",
            ("image_rainbows",),
            ("release_blonde", "events_listening"),
            {
                "block:events_listening": [74, 731, 720, 858],
                "block:release_blonde": [74, 127, 720, 721],
                "section:record_room:colophon": [74, 868, 720, 958],
                "section:record_room:header": [74, 107, 720, 121],
            },
            [75, 127, 253, 253],
        ),
        (
            "record_room",
            "phone",
            RECORD_PHONE_CONTROL_NONCOL,
            96,
            "plate_hero",
            ("image_rainbows", "events_listening"),
            ("release_blonde",),
            {
                "block:release_blonde": [22, 79, 368, 568],
                "section:record_room:colophon": [22, 578, 368, 688],
                "section:record_room:header": [22, 60, 368, 73],
            },
            [23, 79, 133, 133],
        ),
        (
            "night_out",
            "a4",
            NIGHT_A4_CONTROL_NONCOL,
            87,
            "essay_lead",
            ("release_blonde",),
            ("article_nightout", "image_graduation", "events_nightout"),
            {
                "block:article_nightout": [74, 127, 720, 554],
                "block:events_nightout": [74, 707, 720, 834],
                "block:image_graduation": [74, 562, 720, 699],
                "section:night_out:colophon": [74, 842, 720, 932],
                "section:night_out:header": [74, 107, 720, 121],
            },
            [78, 562, 91, 91],
        ),
        (
            "night_out",
            "phone",
            NIGHT_PHONE_CONTROL_NONCOL,
            31,
            "essay_lead",
            ("release_blonde",),
            ("article_nightout", "image_graduation", "events_nightout"),
            {
                "block:article_nightout": [22, 79, 368, 300],
                "block:events_nightout": [22, 448, 368, 609],
                "block:image_graduation": [22, 308, 368, 440],
                "section:night_out:colophon": [22, 617, 368, 753],
                "section:night_out:header": [22, 60, 368, 73],
            },
            [26, 308, 72, 72],
        ),
    )
    for (
        pack_name,
        frame,
        expected_hash,
        slack,
        form,
        dropped,
        blocks,
        footprints,
        picture_rect,
    ) in expectations:
        if pack_name == "record_room":
            contract, preview, style = record_contract, record_preview, record_style
        else:
            contract, preview, style = night_contract, night_preview, night_style
        result = compose_section(style, contract, preview.input, frame, page_id=pack_name)
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert result.form == form
        assert result.dropped == dropped
        assert page.slack_px == slack
        assert tuple(ordered_blocks(page)) == blocks
        assert noncolophon_silhouette_sha(page) == expected_hash
        assert block_footprints(page) == footprints
        picture = next(one for one in page.primitives if one.type == "picture")
        assert [picture.x_px, picture.y_px, picture.w_px, picture.h_px] == picture_rect
        for offer in preview.input.sources:
            assert emit_offer_errors(result, offer) == []
        assert_no_contradictory_reasons(result)

    for frame in ("a4", "phone"):
        group_forms = set()
        group_drops = set()
        group_blocks = set()
        group_membership = set()
        group_cuts = set()
        group_text = set()
        for seed in SEEDS:
            input_ = record_preview.input.model_copy(update={"seed": seed})
            result = compose_section(
                record_style, record_contract, input_, frame, page_id="record_room"
            )
            assert not result.refused and result.plan is not None
            page = result.plan.pages[0]
            assert_plan_bounds(result, record_style, frame)
            group_forms.add(str(result.form))
            group_drops.add(result.dropped)
            group_blocks.add(tuple(ordered_blocks(page)))
            group_membership.add(tuple(sorted(emitted_ids(page))))
            group_cuts.add(
                tuple(
                    (entry.params["source"], entry.params["kept"], entry.params["total"])
                    for entry in reasons_with(result, "body_truncated")
                )
            )
            group_text.add(tuple(noncolophon_text(page)))
            assert_no_contradictory_reasons(result)
            assert not reasons_with(result, "form_preference_yielded")
            assert "release_blonde" in emitted_ids(page)
            for offer in record_preview.input.sources:
                assert emit_offer_errors(result, offer) == []
            events = source_primitives(page, "events_listening")
            if frame == "a4":
                assert len(events) == 12
            else:
                assert events == []
        assert len(group_forms) == 1 and group_forms == {"plate_hero"}
        assert len(group_drops) == 1
        assert len(group_blocks) == 1 and len(group_membership) == 1
        assert len(group_cuts) == 1 and group_cuts == {()}
        assert len(group_text) == 1

        night_forms = set()
        night_drops = set()
        night_blocks = set()
        night_membership = set()
        night_cuts = set()
        night_text = set()
        for seed in SEEDS:
            input_ = night_preview.input.model_copy(update={"seed": seed})
            result = compose_section(
                night_style, night_contract, input_, frame, page_id="night_out"
            )
            assert not result.refused and result.plan is not None
            page = result.plan.pages[0]
            assert_plan_bounds(result, night_style, frame)
            night_forms.add(str(result.form))
            night_drops.add(result.dropped)
            night_blocks.add(tuple(ordered_blocks(page)))
            night_membership.add(tuple(sorted(emitted_ids(page))))
            truncations = reasons_with(result, "body_truncated")
            night_cuts.add(
                tuple(
                    (entry.params["source"], entry.params["kept"], entry.params["total"])
                    for entry in truncations
                )
            )
            night_text.add(tuple(noncolophon_text(page)))
            assert_no_contradictory_reasons(result)
            assert not reasons_with(result, "form_preference_yielded")
            if frame == "a4":
                assert result.used_paragraphs == 4
                assert result.total_paragraphs == 4
                assert truncations == []
            else:
                assert result.used_paragraphs == 1
                assert result.total_paragraphs == 4
                assert len(truncations) == 1
            for offer in night_preview.input.sources:
                assert emit_offer_errors(result, offer) == []
        assert len(night_forms) == 1 and night_forms == {"essay_lead"}
        assert len(night_drops) == 1 and night_drops == {("release_blonde",)}
        assert len(night_blocks) == 1 and len(night_membership) == 1
        assert len(night_cuts) == 1
        assert len(night_text) == 1

    forced_band = night_preview.input.model_copy(update={"form_preference": ("band_hero",)})
    banded = compose_section(night_style, night_contract, forced_band, "a4", page_id="night_out")
    assert banded.plan is not None
    assert noncolophon_silhouette_sha(banded.plan.pages[0]) == NIGHT_A4_CONTROL_NONCOL
    forced_plate = night_preview.input.model_copy(update={"form_preference": ("plate_hero",)})
    plated = compose_section(night_style, night_contract, forced_plate, "a4", page_id="night_out")
    assert plated.plan is not None and plated.used_paragraphs == 2
    assert plated.total_paragraphs == 4
    assert block_footprints(plated.plan.pages[0]) == {
        "block:article_nightout": [74, 127, 720, 384],
        "block:events_nightout": [74, 756, 720, 883],
        "block:image_graduation": [74, 392, 720, 748],
        "section:night_out:colophon": [74, 891, 720, 981],
        "section:night_out:header": [74, 107, 720, 121],
    }
    refused_phone = compose_section(
        night_style, night_contract, forced_plate, "phone", page_id="night_out"
    )
    assert refused_phone.refused and refused_phone.plan is None
    assert reasons_with(refused_phone, "no_form_fit")


def test_pressure_neighbors_gap39_neutralises_and_gap42_band_keeps_events() -> None:
    _, contract, preview, style = loaded(RECORD)
    gap39 = clone_contract(contract, gap=39)
    neutral = clone_contract(contract, gap=39, jitter=0)
    compact = clone_contract(contract, gap=42, band=0.19)

    gap39_forms = set()
    gap39_drops = set()
    gap39_blocks = set()
    gap39_membership = set()
    gap39_text = set()
    for seed in SEEDS:
        input_ = preview.input.model_copy(update={"seed": seed})
        result = compose_section(style, gap39, input_, "a4", page_id="record_room")
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert_plan_bounds(result, style, "a4")
        gap39_forms.add(str(result.form))
        gap39_drops.add(result.dropped)
        gap39_blocks.add(tuple(ordered_blocks(page)))
        gap39_membership.add(tuple(sorted(emitted_ids(page))))
        gap39_text.add(tuple(noncolophon_text(page)))
        assert source_primitives(page, "events_listening") == []
        assert reasons_with(result, "seed_applied")
        assert_no_contradictory_reasons(result)
        for offer in preview.input.sources:
            assert emit_offer_errors(result, offer) == []
    assert gap39_forms == {"plate_hero"}
    assert gap39_drops == {("image_rainbows", "events_listening")}
    assert gap39_blocks == {("release_blonde",)}
    assert gap39_membership == {("release_blonde",)}
    assert len(gap39_text) == 1

    neutral_hashes = set()
    for seed in SEEDS:
        input_ = preview.input.model_copy(update={"seed": seed})
        result = compose_section(style, neutral, input_, "a4", page_id="record_room")
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        neutral_hashes.add(noncolophon_silhouette_sha(page))
        assert tuple(ordered_blocks(page)) == ("release_blonde",)
        assert not reasons_with(result, "seed_applied")
    assert neutral_hashes == {NEUTRAL_GAP39_NONCOL}

    gap39_phone_membership = set()
    for seed in SEEDS:
        input_ = preview.input.model_copy(update={"seed": seed})
        result = compose_section(style, gap39, input_, "phone", page_id="record_room")
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert_plan_bounds(result, style, "phone")
        gap39_phone_membership.add(tuple(sorted(emitted_ids(page))))
        assert tuple(ordered_blocks(page)) == ("release_blonde",)
    assert gap39_phone_membership == {("release_blonde",)}

    compact_forms = set()
    compact_drops = set()
    compact_blocks = set()
    compact_membership = set()
    compact_text = set()
    compact_slacks = []
    for seed in SEEDS:
        input_ = preview.input.model_copy(update={"seed": seed})
        result = compose_section(style, compact, input_, "a4", page_id="record_room")
        assert not result.refused and result.plan is not None
        page = result.plan.pages[0]
        assert_plan_bounds(result, style, "a4")
        compact_forms.add(str(result.form))
        compact_drops.add(result.dropped)
        compact_blocks.add(tuple(ordered_blocks(page)))
        compact_membership.add(tuple(sorted(emitted_ids(page))))
        compact_text.add(tuple(noncolophon_text(page)))
        compact_slacks.append(page.slack_px)
        assert len(source_primitives(page, "events_listening")) == 12
        yields = reasons_with(result, "form_preference_yielded")
        assert len(yields) == 1
        params = dict(yields[0].params)
        assert params["knob"] == "emphasis_forms.image_first"
        assert params["preferred"] == "plate_hero"
        assert params["chosen"] == "band_hero"
        assert params["cause"] == "optional_coverage"
        assert params["kept_extra"] == 1
        assert_no_contradictory_reasons(result)
        for offer in preview.input.sources:
            assert emit_offer_errors(result, offer) == []
    assert compact_forms == {"band_hero"}
    assert compact_drops == {("image_rainbows",)}
    assert compact_blocks == {("release_blonde", "events_listening")}
    assert compact_membership == {("events_listening", "release_blonde")}
    assert len(compact_text) == 1
    assert min(compact_slacks) >= 77 and max(compact_slacks) <= 82

    band_input = clone_input(preview.input, preference=("band_hero",))
    band_membership = set()
    for seed in SEEDS:
        input_ = band_input.model_copy(update={"seed": seed})
        result = compose_section(style, compact, input_, "a4", page_id="record_room")
        assert not result.refused and result.plan is not None
        band_membership.add(tuple(sorted(emitted_ids(result.plan.pages[0]))))
        assert not reasons_with(result, "form_preference_yielded")
    assert band_membership == {("events_listening", "release_blonde")}

    compact_phone_membership = set()
    compact_phone_forms = set()
    for seed in SEEDS:
        input_ = preview.input.model_copy(update={"seed": seed})
        result = compose_section(style, compact, input_, "phone", page_id="record_room")
        assert not result.refused and result.plan is not None
        compact_phone_membership.add(tuple(sorted(emitted_ids(result.plan.pages[0]))))
        compact_phone_forms.add(str(result.form))
    assert len(compact_phone_membership) == 1
    assert len(compact_phone_forms) == 1
