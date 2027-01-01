"""Procedural section pack contract, composer, obligations and reader-plan proofs."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import SCHEMA_VERSION, contrast_ratio
from app.curated.contracts.page_plan import PagePlan, Primitive
from app.curated.contracts.palette import palette as house_palette
from app.curated.contracts.picture_facts import (
    PaletteCluster,
    PictureCutout,
    PicturePalette,
    PictureRendition,
    of,
)
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionObligation,
    SectionRequirement,
)
from app.curated.flow.section_engine import (
    check_obligations,
    compose_section,
    compose_sections,
    resolve_section,
)
from app.curated.flow.section_palette import derive_palette
from app.curated.flow.section_result import BuiltBlock, Resolution, SectionResult
from app.curated.style_packs import PACKS, pack_style, read_section_pack

RECORD = PACKS / "record_room"
NIGHT = PACKS / "night_out"


def loaded(pack: Path):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def texts(page) -> list[str]:
    out: list[str] = []
    for primitive in page.primitives:
        if primitive.type in ("text", "rows"):
            out.extend(line.text for line in primitive.lines)
    return out


def source_primitives(page, source_id: str) -> list[Primitive]:
    return [one for one in page.primitives if one.item_id == source_id]


def picture_of(offer) -> Picture:
    assert offer.picture is not None
    return offer.picture


def plan_of(result: SectionResult) -> PagePlan:
    assert result.plan is not None
    return result.plan


def resolution_of(result: SectionResult) -> Resolution:
    return cast(Resolution, result.runs["resolution"])


def non_colophon_texts(page) -> list[str]:
    return [
        line.text
        for one in page.primitives
        if not (one.group_id or "").endswith(":colophon") and one.type in ("text", "rows")
        for line in one.lines
    ]


def test_installed_section_packs_load_through_the_house_pack_contract() -> None:
    house = pack_style(PACKS / "essays")
    assert house.pack is not None
    for pack in (RECORD, NIGHT):
        manifest, contract, preview, style = loaded(pack)
        assert manifest.kind == "section"
        assert manifest.provides == (f"section:{manifest.id}",)
        assert style.name == manifest.id
        assert style.pack is not None and style.pack.id == manifest.id
        assert len(style.pack.digest) == 64
        assert contract.schema_version == SCHEMA_VERSION
        assert preview.frames == ("a4", "phone")
        assert preview.input.sources
        assert style.types
        assert style.desk_row("essays") is None
    house_name = pack_style(PACKS / "essays").name
    assert house_name == "essays"


def test_two_data_only_section_consumers_compose_visibly_different_papers() -> None:
    _, record_contract, record_preview, record_style = loaded(RECORD)
    _, night_contract, night_preview, night_style = loaded(NIGHT)
    record = compose_sections(
        record_style,
        record_contract,
        record_preview.input,
        frames=record_preview.frames,
        page_id="record_room",
    )
    night = compose_sections(
        night_style,
        night_contract,
        night_preview.input,
        frames=night_preview.frames,
        page_id="night_out",
    )
    for frame in ("a4", "phone"):
        assert not record[frame].refused
        assert not night[frame].refused
        assert record[frame].plan is not None
        assert night[frame].plan is not None
    record_plan = plan_of(record["a4"])
    night_plan = plan_of(night["a4"])
    assert record["a4"].form == "plate_hero"
    assert night["a4"].form == "essay_lead"
    assert record_plan.palette.paper != night_plan.palette.paper
    assert record_plan.palette.ink != night_plan.palette.ink
    record_text = " ".join(texts(record_plan.pages[0]))
    night_text = " ".join(texts(night_plan.pages[0]))
    assert "Blonde" in record_text and "Frank Ocean" in record_text
    assert "After hours" in night_text and "Night desk fixture" in night_text
    assert "essay_lead" in night_text
    assert record_plan.model_dump_json() != night_plan.model_dump_json()
    assert resolution_of(record["a4"]).ordered[0].id == "release_blonde"
    assert resolution_of(night["a4"]).ordered[0].id == "article_nightout"


def test_derived_and_arranged_modes_order_follow_explicit_or_contract_data() -> None:
    _, contract, preview, style = loaded(RECORD)
    derived = resolve_section(contract, preview.input)
    assert derived.status == "ok"
    assert [one.id for one in derived.ordered] == [
        "release_blonde",
        "image_rainbows",
        "events_listening",
    ]
    assert derived.featured is not None
    assert derived.featured.id == "release_blonde"
    assert any(code.code == "feature_derived" for code in derived.reasons)
    changed = preview.input.model_copy(
        update={
            "mode": "arranged",
            "constraints": preview.input.constraints.model_copy(
                update={"assignments": ("events_listening", "release_blonde")}
            ),
            "reading_order": ("events_listening", "release_blonde"),
        }
    )
    arranged = resolve_section(contract, changed)
    assert arranged.status == "ok"
    assert [one.id for one in arranged.ordered] == ["events_listening", "release_blonde"]
    assert any(code.code == "assignments_explicit" for code in arranged.reasons)
    result = compose_section(style, contract, changed, "a4", page_id="record_room")
    page = plan_of(result).pages[0]
    event_index = min(
        index for index, one in enumerate(page.primitives) if one.item_id == "events_listening"
    )
    release_index = min(
        index for index, one in enumerate(page.primitives) if one.item_id == "release_blonde"
    )
    assert event_index < release_index


def test_contradictory_and_unknown_requests_refuse_with_structured_reasons() -> None:
    _, contract, preview, style = loaded(RECORD)
    base = preview.input

    def code_for(**update) -> str:
        changed = base.model_copy(update=update)
        result = compose_section(style, contract, changed, "a4", page_id="record_room")
        assert result.refused and result.plan is None
        return result.reasons[-1].code

    constraints = base.constraints
    assert (
        code_for(
            mode="arranged",
            constraints=constraints.model_copy(update={"assignments": ("missing",)}),
        )
        == "assignment_unknown"
    )
    assert (
        code_for(
            mode="arranged",
            constraints=constraints.model_copy(
                update={"assignments": ("release_blonde", "release_blonde")}
            ),
        )
        == "assignment_duplicate"
    )
    assert (
        code_for(
            mode="arranged",
            constraints=constraints.model_copy(
                update={"assignments": ("release_blonde",), "featured_source": "nope"}
            ),
        )
        == "featured_unknown"
    )
    assert (
        code_for(
            mode="arranged",
            constraints=constraints.model_copy(
                update={"assignments": ("release_blonde",), "featured_source": "image_rainbows"}
            ),
        )
        == "featured_not_assigned"
    )
    assert (
        code_for(
            constraints=constraints.model_copy(
                update={"require": (SectionRequirement(code="bogus.code"),)}
            )
        )
        == "unknown_code"
    )
    assert (
        code_for(constraints=constraints.model_copy(update={"optional": ("missing",)}))
        == "optional_unknown"
    )
    assert (
        code_for(constraints=constraints.model_copy(update={"optional": ("release_blonde",)}))
        == "optional_protected"
    )
    assert code_for(reading_order=("release_blonde",)) == "reading_order_incomplete"
    assert (
        code_for(
            reading_order=(
                "release_blonde",
                "image_rainbows",
                "events_listening",
                "events_listening",
            )
        )
        == "reading_order_duplicate"
    )
    assert (
        code_for(
            constraints=constraints.model_copy(
                update={
                    "optional": (),
                    "require": (
                        SectionRequirement(code="source.featured", source="events_listening"),
                    ),
                }
            )
        )
        == "require_unsatisfied"
    )
    protected = constraints.model_copy(
        update={
            "optional": ("events_listening",),
            "require": (SectionRequirement(code="source_present", source="events_listening"),),
        }
    )
    protected_result = compose_section(
        style,
        contract,
        base.model_copy(update={"constraints": protected}),
        "phone",
        page_id="record_room",
    )
    assert protected_result.refused and protected_result.plan is None
    assert any(one.code == "optional_protected" for one in protected_result.reasons)
    allowed = constraints.model_copy(
        update={
            "allowed_capabilities": ("tracklist", "image"),
            "forbidden": ("image_rainbows",),
            "optional": (),
            "require": (SectionRequirement(code="capabilities_allowed"),),
        }
    )
    changed = base.model_copy(update={"constraints": allowed})
    resolved = resolve_section(contract, changed)
    assert resolved.status == "ok"
    assert [one.id for one in resolved.ordered] == ["release_blonde"]
    kinds = {one.code for one in resolved.reasons}
    assert "source_forbidden" in kinds and "capability_not_allowed" in kinds


def test_invalid_offers_are_excluded_not_silently_printed() -> None:
    _, contract, preview, style = loaded(RECORD)
    sources = list(preview.input.sources)
    release = sources[0].model_copy(
        update={"facts": sources[0].facts.model_copy(update={"rows_complete": False})}
    )
    events = sources[2].model_copy(
        update={
            "facts": sources[2].facts.model_copy(
                update={
                    "events": (
                        sources[2].facts.events[0].model_copy(update={"at": "2026-12-24T20:00:00"}),
                    )
                }
            )
        }
    )
    image = sources[1].model_copy(
        update={
            "facts": sources[1].facts.model_copy(update={"caption": None}),
            "picture": picture_of(sources[1]).model_copy(update={"caption": None}),
        }
    )
    changed = preview.input.model_copy(
        update={
            "constraints": preview.input.constraints.model_copy(
                update={
                    "allowed_capabilities": ("tracklist", "image", "timeline"),
                    "optional": (),
                    "require": (),
                    "palette_from": None,
                }
            ),
            "sources": (release, image, events),
        }
    )
    result = compose_section(style, contract, changed, "a4", page_id="record_room")
    assert result.refused and result.plan is None
    codes = {one.code for one in result.reasons}
    assert "rows_not_complete" in codes
    assert "event_invalid" in codes
    assert "caption_missing" in codes
    assert "empty_section" in codes
    bad_zone = sources[2].model_copy(
        update={"facts": sources[2].facts.model_copy(update={"zone": "Not/AZone"})}
    )
    changed_zone = preview.input.model_copy(
        update={
            "sources": (bad_zone,),
            "constraints": SectionConstraints(allowed_capabilities=("timeline",)),
        }
    )
    zone_result = resolve_section(contract, changed_zone)
    assert zone_result.status == "refused"
    assert any(one.code == "zone_invalid" for one in zone_result.reasons)


def test_hard_obligations_reject_split_impossible_or_unresolved_relations() -> None:
    _, contract, preview, style = loaded(RECORD)
    impossible = contract.model_copy(
        update={
            "obligations": (
                SectionObligation(
                    code="before", a="ordered_rows:credit", b="ordered_rows:tracklist"
                ),
            )
        }
    )
    result = compose_section(style, impossible, preview.input, "a4", page_id="record_room")
    assert result.refused and result.plan is None
    codes = [one.code for one in result.reasons]
    assert "obligation_violated" in codes
    assert "no_form_fit" in codes
    unresolved = contract.model_copy(
        update={
            "obligations": (
                SectionObligation(
                    code="together",
                    a="ordered_rows:credit",
                    b="ordered_rows:missing",
                    max_gap_px=5,
                ),
            )
        }
    )
    result2 = compose_section(style, unresolved, preview.input, "a4", page_id="record_room")
    assert result2.refused and result2.plan is None
    assert any(one.code == "obligation_unresolved" for one in result2.reasons)
    absent_kind = contract.model_copy(
        update={
            "obligations": (
                SectionObligation(
                    code="protected",
                    a="prose:body",
                    b="picture:picture",
                    min_gap_px=0,
                ),
            )
        }
    )
    composed = compose_section(style, absent_kind, preview.input, "a4", page_id="record_room")
    assert not composed.refused and composed.plan is not None
    primitive = Primitive(type="rule", role="rule", x_px=0, y_px=0, w_px=10, h_px=1)
    block = BuiltBlock(
        source_id="x",
        kind="ordered_rows",
        primitives=[primitive],
        boxes={"title": (0, 0, 10, 10)},
        height=10,
    )
    problems = check_obligations((), [block], {"x": 0})
    assert any(one.code == "block_incomplete" for one in problems)


def test_palette_is_content_derived_contrast_safe_and_falls_back_honestly() -> None:
    _, contract, preview, style = loaded(RECORD)
    source = preview.input.sources[0]
    result = derive_palette(style, contract.palette_targets, source, "featured_image")
    assert result.digest == of(picture_of(source)).content_hash
    assert result.source == source.id
    assert result.fallback_cause is None
    ink = contrast_ratio(result.palette.ink, result.palette.paper)
    soft = contrast_ratio(result.palette.soft, result.palette.paper)
    accent = contrast_ratio(result.palette.accent, result.palette.paper)
    assert ink >= contract.palette_targets.ink
    assert soft >= contract.palette_targets.soft
    assert accent >= contract.palette_targets.accent
    codes = [one.code for one in result.reasons]
    assert "derived" in codes and "source_selected" in codes and "role_contrast" in codes
    selected = next(one for one in result.reasons if one.code == "source_selected")
    assert selected.params["content_hash"] == of(picture_of(source)).content_hash
    assert selected.params["revision"] == "section-palette-v1"

    no_palette = source.model_copy(
        update={
            "picture": picture_of(source).model_copy(
                update={"facts": picture_of(source).facts.model_copy(update={"palette": None})}
            )
        }
    )
    fallback = derive_palette(style, contract.palette_targets, no_palette, "featured_image")
    assert fallback.fallback_cause == "no_picture_palette"
    assert fallback.palette == house_palette(style)
    assert any(one.code == "fallback" for one in fallback.reasons)

    no_digest = source.model_copy(
        update={
            "picture": picture_of(source).model_copy(
                update={"facts": picture_of(source).facts.model_copy(update={"content_hash": None})}
            )
        }
    )
    unbound = derive_palette(style, contract.palette_targets, no_digest, "featured_image")
    assert unbound.fallback_cause == "unmeasured_content_hash"

    clusters = (
        PaletteCluster(hex="#c8b060", share=0.4, L=0.55, C=0.30, H=55.0),
        PaletteCluster(hex="#e8e0a0", share=0.35, L=0.75, C=0.25, H=60.0),
        PaletteCluster(hex="#f4efc0", share=0.25, L=0.90, C=0.20, H=60.0),
    )
    yellow_palette = PicturePalette(
        night="#c8b060",
        accent="#e8e0a0",
        ink="#c8b060",
        chroma=0.3,
        clusters=clusters,
    )
    yellow = source.model_copy(
        update={
            "picture": picture_of(source).model_copy(
                update={
                    "facts": picture_of(source).facts.model_copy(
                        update={"palette": yellow_palette, "content_hash": "f" * 64}
                    )
                }
            )
        }
    )
    adjusted = derive_palette(style, contract.palette_targets, yellow, "featured_image")
    assert adjusted.fallback_cause is None
    assert (
        contrast_ratio(adjusted.palette.ink, adjusted.palette.paper) >= contract.palette_targets.ink
    )
    assert any(one.code in ("contrast_adjusted", "accent_adjusted") for one in adjusted.reasons)
    checks = [
        one for one in adjusted.reasons if one.code in ("contrast_adjusted", "accent_adjusted")
    ]
    assert all(
        float(str(one.params["achieved"])) >= float(str(one.params["target"])) for one in checks
    )

    monochrome = PicturePalette(
        night="#202020",
        accent="#404040",
        ink="#202020",
        chroma=0.0,
        clusters=(
            PaletteCluster(hex="#202020", share=0.6, L=0.1, C=0.0, H=0.0),
            PaletteCluster(hex="#f0f0f0", share=0.4, L=0.9, C=0.0, H=0.0),
        ),
    )
    grey = source.model_copy(
        update={
            "picture": picture_of(source).model_copy(
                update={
                    "facts": picture_of(source).facts.model_copy(
                        update={"palette": monochrome, "content_hash": "a" * 64}
                    )
                }
            )
        }
    )
    grey_result = derive_palette(style, contract.palette_targets, grey, "featured_image")
    assert grey_result.fallback_cause == "no_chromatic_swatch"


def test_rendition_identity_cutout_authorization_and_no_upscale() -> None:
    _, contract, preview, style = loaded(RECORD)
    source = preview.input.sources[0]
    facts = picture_of(source).facts
    renditions = (
        PictureRendition(url="https://img.test/1280.jpg", w_px=1280, h_px=1280),
        PictureRendition(url="https://img.test/640.jpg", w_px=640, h_px=640),
    )
    cutout = PictureCutout(
        url="/cutouts/abc.webp", model="matte-x", kind="object", px_w=500, px_h=500, holds_px=500
    )
    lensed = source.model_copy(
        update={
            "picture": picture_of(source).model_copy(
                update={
                    "facts": facts.model_copy(
                        update={
                            "renditions": renditions,
                            "cutout": cutout,
                            "content_hash": "b" * 64,
                        }
                    )
                }
            )
        }
    )
    input_ = preview.input.model_copy(
        update={
            "constraints": preview.input.constraints.model_copy(
                update={"allowed_kinds": ("release",), "optional": (), "require": ()}
            ),
            "sources": (lensed,),
        }
    )
    contract_cut = contract.model_copy(update={"allow_cutout": True})
    result = compose_section(style, contract_cut, input_, "a4", page_id="record_room")
    assert not result.refused and result.plan is not None
    picture = next(one for one in result.plan.pages[0].primitives if one.type == "picture")
    native_w = of(picture_of(lensed)).capacity.px_w
    assert native_w is not None
    assert picture.w_px <= native_w and picture.h_px <= native_w
    assert picture.picture_scale is not None
    assert picture.picture_scale.factor is not None
    assert picture.picture_scale.factor <= 1.0
    assert picture.picture_rendition is not None
    assert picture.picture_rendition.w_px == 640
    assert picture.src == "https://img.test/640.jpg"
    assert picture.clip is not None and picture.clip.cutout_src == "/cutouts/abc.webp"
    codes = {one.code for one in result.reasons}
    assert "selected" in codes
    assert "cutout_applied" in codes
    assert "seed_applied" in codes

    small = source.model_copy(
        update={
            "picture": picture_of(source).model_copy(
                update={
                    "facts": facts.model_copy(
                        update={
                            "cutout": cutout.model_copy(update={"holds_px": 10}),
                            "content_hash": "b" * 64,
                        }
                    )
                }
            )
        }
    )
    input_small = input_.model_copy(update={"sources": (small,)})
    clipped = compose_section(style, contract_cut, input_small, "a4", page_id="record_room")
    assert clipped.plan is not None
    picture_small = next(one for one in clipped.plan.pages[0].primitives if one.type == "picture")
    assert picture_small.clip is None
    assert any(one.code == "mask_too_small" for one in clipped.reasons)

    unauthorised = compose_section(style, contract, input_, "a4", page_id="record_room")
    assert unauthorised.plan is not None
    picture_plain = next(
        one for one in unauthorised.plan.pages[0].primitives if one.type == "picture"
    )
    assert picture_plain.clip is None
    assert any(one.code == "cutout_not_authorized" for one in unauthorised.reasons)


def test_events_timeline_is_computed_from_explicit_instants_once() -> None:
    _, contract, preview, style = loaded(RECORD)
    result = compose_section(style, contract, preview.input, "a4", page_id="record_room")
    assert not result.refused and result.plan is not None
    events = source_primitives(result.plan.pages[0], "events_listening")
    assert events
    event_labels = [one for one in events if one.type == "text" and one.role == "credit"]
    label_texts = [line.text for one in event_labels for line in one.lines]
    expected = [event.label for event in preview.input.sources[2].facts.events]
    for label in expected:
        assert label_texts.count(label) == 1
    time_texts = [
        line.text
        for one in events
        if one.type == "text"
        for line in one.lines
        if line.text in {"18:30", "19:15", "20:00", "21:30"}
    ]
    assert sorted(time_texts) == ["18:30", "19:15", "20:00", "21:30"]
    shapes = [one for one in events if one.type == "shape"]
    assert len(shapes) == 1
    circles = [mark for mark in shapes[0].shape if mark.kind == "circle"]
    assert len(circles) == 4
    axis = [one for one in events if one.type == "rule"]
    assert len(axis) == 1
    xs = sorted(cast(float, mark.cx) for mark in circles)
    assert len(set(xs)) == 4
    assert not any(one.type == "rows" for one in events)

    source_events = preview.input.sources[2]
    first = source_events.facts.events[0]
    same = source_events.model_copy(
        update={
            "facts": source_events.facts.model_copy(
                update={
                    "events": (
                        first,
                        first.model_copy(update={"id": "e_tie", "label": "Tie"}),
                    )
                }
            )
        }
    )
    zero_input = preview.input.model_copy(
        update={
            "constraints": SectionConstraints(
                allowed_capabilities=("timeline",),
                optional=(),
                require=(),
                palette_from=None,
            ),
            "sources": (same,),
        }
    )
    zero = compose_section(style, contract, zero_input, "a4", page_id="record_room")
    assert zero.plan is not None
    assert any(one.code == "timeline_list_only" for one in zero.reasons)
    zero_events = source_primitives(zero.plan.pages[0], "events_listening")
    assert not any(one.type in ("shape", "rule") for one in zero_events)
    rows = [one for one in zero_events if one.type == "rows"]
    assert len(rows) == 1 and len(rows[0].lines) == 2
