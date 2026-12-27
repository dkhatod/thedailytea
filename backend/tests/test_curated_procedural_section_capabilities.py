"""Dynamic plugin material kinds, capability routing, degradation and no-upscale proofs."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_facts import PictureRendition
from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionFacts,
    SectionInput,
    SectionObligation,
    SectionOffer,
    SectionRequirement,
)
from app.curated.flow.section_engine import compose_section, resolve_section
from app.curated.flow.section_obligations import check_obligations
from app.curated.flow.section_result import BuiltBlock, Resolution, SectionResult
from app.curated.style_packs import PACKS, pack_style, read_section_pack

RECORD = PACKS / "record_room"
NIGHT = PACKS / "night_out"


def resolution_of(result: SectionResult) -> Resolution:
    return cast(Resolution, result.runs["resolution"])


def loaded(pack: Path):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def synthetic_prose(offer_id: str = "zine_issue", capabilities: tuple[str, ...] = ("body", "deck")):
    return SectionOffer(
        id=offer_id,
        kind="zine_issue",
        capabilities=capabilities,
        priority=1,
        facts=SectionFacts(
            title="The block zine",
            deck="Two paragraphs on one page.",
            byline="Corner press",
            reading_minutes=2,
            body=("First paragraph of the zine.", "Second paragraph of the zine."),
        ),
        credit="Synthetic fixture source.",
    )


def test_plugin_material_kind_and_capability_are_data_only_and_degrade_honestly() -> None:
    _, contract, preview, style = loaded(RECORD)
    offer = synthetic_prose()
    packages = SectionInput(
        id="zine",
        name="Zine",
        mode="derived",
        seed=7,
        constraints=SectionConstraints(
            required_capabilities=("body",),
            palette_from=None,
        ),
        sources=(offer,),
    )
    result = compose_section(style, contract, packages, "a4", page_id="record_room")
    assert not result.refused and result.plan is not None
    page = result.plan.pages[0]
    blocks = [one for one in page.primitives if one.item_id == "zine_issue"]
    assert blocks
    assert any(one.role == "title" for one in blocks)
    assert any(one.role == "body" for one in blocks)
    selected = next(one for one in result.reasons if one.code == "capability_selected")
    assert selected.params["capability"] == "body"
    assert selected.params["form"] == "prose"
    assert resolution_of(result).forms["zine_issue"] == "prose"

    new_tag = contract.model_copy(
        update={
            "capability_blocks": {**contract.capability_blocks, "zine_text": "prose"},
            "capability_scores": {**contract.capability_scores, "zine_text": 50},
        }
    )
    new_offer = synthetic_prose("zine_new", capabilities=("zine_text",))
    new_input = packages.model_copy(
        update={
            "id": "zine_new",
            "name": "Zine new",
            "constraints": packages.constraints.model_copy(
                update={"required_capabilities": ("zine_text",)}
            ),
            "sources": (new_offer,),
        }
    )
    added = compose_section(style, new_tag, new_input, "a4", page_id="record_room")
    assert not added.refused and added.plan is not None
    assert resolution_of(added).forms["zine_new"] == "prose"
    assert any(
        one.code == "capability_selected" and one.params["capability"] == "zine_text"
        for one in added.reasons
    )

    without_body = contract.model_copy(
        update={
            "capability_blocks": {
                key: value
                for key, value in contract.capability_blocks.items()
                if key not in ("body", "prose")
            }
        }
    )
    release = next(one for one in preview.input.sources if one.id == "release_blonde")
    degraded_input = packages.model_copy(
        update={
            "id": "degraded",
            "name": "Degraded",
            "constraints": SectionConstraints(
                required_capabilities=("body",),
                palette_from=None,
            ),
            "sources": (release, offer),
        }
    )
    resolved = resolve_section(without_body, degraded_input)
    assert resolved.status == "refused"
    codes = [one.code for one in resolved.reasons]
    assert "capability_unsupported" in codes
    assert "capability_missing" in codes
    degraded = compose_section(style, without_body, degraded_input, "a4", page_id="record_room")
    assert degraded.refused and degraded.plan is None

    only_allowed = packages.model_copy(
        update={
            "id": "allowed",
            "name": "Allowed",
            "constraints": SectionConstraints(
                allowed_capabilities=("tracklist",),
                palette_from=None,
            ),
            "sources": (offer,),
        }
    )
    not_allowed = compose_section(style, contract, only_allowed, "a4", page_id="record_room")
    assert not_allowed.refused and not_allowed.plan is None
    assert any(one.code == "capability_not_allowed" for one in not_allowed.reasons)
    assert any(one.code == "empty_section" for one in not_allowed.reasons)


def test_every_require_source_protects_optional_material_from_fit_drop() -> None:
    _, contract, preview, style = loaded(RECORD)
    base = preview.input
    for code, source in (
        ("source_present", "events_listening"),
        ("start_times_sole_presentation", "events_listening"),
        ("palette_from", "events_listening"),
    ):
        constraints = base.constraints.model_copy(
            update={
                "optional": (source,),
                "require": (SectionRequirement(code=code, source=source),),
            }
        )
        result = compose_section(
            style,
            contract,
            base.model_copy(update={"constraints": constraints}),
            "phone",
            page_id="record_room",
        )
        assert result.refused and result.plan is None
        assert any(one.code == "optional_protected" for one in result.reasons)
    _, night_contract, night_preview, night_style = loaded(NIGHT)
    night_constraints = night_preview.input.constraints.model_copy(
        update={
            "optional": ("release_blonde",),
            "require": (SectionRequirement(code="ordered_rows_as_card", source="release_blonde"),),
        }
    )
    contradicted = compose_section(
        night_style,
        night_contract,
        night_preview.input.model_copy(update={"constraints": night_constraints}),
        "a4",
        page_id="night_out",
    )
    assert contradicted.refused and contradicted.plan is None
    assert any(one.code == "optional_protected" for one in contradicted.reasons)


def test_engine_has_no_closed_material_kind_branches() -> None:
    flow = Path(__file__).resolve().parents[1] / "app" / "curated" / "flow"
    for name in (
        "section_resolve.py",
        "section_blocks.py",
        "section_timeline.py",
        "section_engine.py",
    ):
        text = (flow / name).read_text(encoding="utf-8")
        assert "offer.kind ==" not in text
        assert "offer.kind in" not in text
        for closed in ('"release"', '"article"', '"events"'):
            assert closed not in text


def test_section_reason_codes_are_asserted_by_behavior() -> None:
    _, contract, preview, style = loaded(RECORD)
    base = preview.input
    result = compose_section(style, contract, base, "a4", page_id="record_room")
    codes = {one.code for one in result.reasons}
    assert {
        "mode_selected",
        "assignments_derived",
        "hero_image_selected",
        "fit_measured",
        "single_file",
        "soft_adjusted",
    } <= codes
    assert result.plan is not None
    picture = next(one for one in result.plan.pages[0].primitives if one.type == "picture")
    assert picture.picture_scale is not None
    assert "image_sized" in {one.code for one in picture.picture_scale.reasons}
    arranged_constraints = base.constraints.model_copy(
        update={
            "assignments": ("release_blonde", "events_listening"),
            "featured_source": "release_blonde",
            "optional": (),
            "require": (),
        }
    )
    arranged = compose_section(
        style,
        contract,
        base.model_copy(update={"mode": "arranged", "constraints": arranged_constraints}),
        "a4",
        page_id="record_room",
    )
    assert "featured_source_satisfied" in {one.code for one in arranged.reasons}
    default_constraints = base.constraints.model_copy(
        update={
            "assignments": ("release_blonde", "events_listening"),
            "featured_source": None,
            "optional": (),
            "require": (),
        }
    )
    default = resolve_section(
        contract, base.model_copy(update={"mode": "arranged", "constraints": default_constraints})
    )
    assert "feature_default_assigned" in {one.code for one in default.reasons}
    events = preview.input.sources[2]
    events_input = base.model_copy(
        update={
            "constraints": SectionConstraints(
                allowed_capabilities=("timeline",),
                required_capabilities=(),
                optional=(),
                require=(),
                palette_from="events_listening",
            ),
            "sources": (events,),
        }
    )
    event_codes = {one.code for one in resolve_section(contract, events_input).reasons}
    assert "no_image_available" in event_codes
    assert "source_unavailable" in event_codes
    bad_contract = contract.model_copy(
        update={
            "obligations": (
                SectionObligation(
                    code="together",
                    a="ordered_rows:tracklist",
                    b="ordered_rows:credit",
                ),
            )
        }
    )
    invalid = resolve_section(bad_contract, base)
    assert invalid.status == "refused"
    assert "obligation_invalid" in {one.code for one in invalid.reasons}
    unknown_order = resolve_section(
        contract, base.model_copy(update={"reading_order": ("missing",)})
    )
    assert "reading_order_unknown" in {one.code for one in unknown_order.reasons}
    bad_prose = synthetic_prose("missing_title").model_copy(
        update={"facts": synthetic_prose("missing_title").facts.model_copy(update={"title": None})}
    )
    missing_facts = resolve_section(
        contract,
        base.model_copy(
            update={
                "constraints": SectionConstraints(
                    allowed_capabilities=("body",),
                    required_capabilities=(),
                    optional=(),
                    require=(),
                ),
                "sources": (bad_prose,),
            }
        ),
    )
    assert "facts_missing" in {one.code for one in missing_facts.reasons}
    image_missing = SectionOffer(
        id="image_missing",
        kind="image",
        capabilities=("image",),
        facts=SectionFacts(caption="Caption", credit="Credit"),
    )
    missing_image = resolve_section(
        contract,
        base.model_copy(
            update={
                "constraints": SectionConstraints(
                    allowed_capabilities=("image",),
                    required_capabilities=(),
                    optional=(),
                    require=(),
                ),
                "sources": (image_missing,),
            }
        ),
    )
    assert "image_missing" in {one.code for one in missing_image.reasons}
    image_source = preview.input.sources[1]
    image_picture = image_source.picture
    assert image_picture is not None
    no_credit = image_source.model_copy(
        update={
            "facts": image_source.facts.model_copy(update={"credit": None}),
            "picture": image_picture.model_copy(update={"credit": None}),
        }
    )
    no_credit_result = resolve_section(
        contract,
        base.model_copy(
            update={
                "constraints": SectionConstraints(
                    allowed_capabilities=("image",),
                    required_capabilities=(),
                    optional=(),
                    require=(),
                ),
                "sources": (no_credit,),
            }
        ),
    )
    assert "credit_missing" in {one.code for one in no_credit_result.reasons}
    unavailable = image_source.model_copy(
        update={
            "picture": image_picture.model_copy(
                update={
                    "facts": image_picture.facts.model_copy(
                        update={
                            "affordance": image_picture.facts.affordance.model_copy(
                                update={"usable_work_art": False, "refusal": "missing_file"}
                            )
                        }
                    )
                }
            )
        }
    )
    unavailable_result = resolve_section(
        contract,
        base.model_copy(
            update={
                "constraints": SectionConstraints(
                    allowed_capabilities=("image",),
                    required_capabilities=(),
                    optional=(),
                    require=(),
                ),
                "sources": (unavailable,),
            }
        ),
    )
    assert "image_unavailable" in {one.code for one in unavailable_result.reasons}
    release = preview.input.sources[0]
    release_picture = release.picture
    assert release_picture is not None
    lensed_release = release.model_copy(
        update={
            "picture": release_picture.model_copy(
                update={
                    "facts": release_picture.facts.model_copy(
                        update={
                            "renditions": (
                                PictureRendition(
                                    url="https://img.test/small.jpg", w_px=50, h_px=50
                                ),
                            )
                        }
                    )
                }
            )
        }
    )
    small_input = base.model_copy(
        update={
            "constraints": SectionConstraints(
                allowed_capabilities=("tracklist",),
                required_capabilities=(),
                optional=(),
                require=(),
                palette_from=None,
            ),
            "sources": (lensed_release,),
        }
    )
    below = compose_section(style, contract, small_input, "a4", page_id="record_room")
    assert "below_density" in {one.code for one in below.reasons}
    rule_a = Primitive(type="rule", role="rule", x_px=0, y_px=0, w_px=1, h_px=1, item_id="x")
    rule_none = Primitive(type="rule", role="rule", x_px=0, y_px=1, w_px=1, h_px=1, item_id=None)
    split_block = BuiltBlock(
        source_id="x",
        kind="ordered_rows",
        primitives=[rule_a, rule_none],
        boxes={"title": (0, 0, 1, 1), "tracklist": (0, 0, 1, 2)},
        height=2,
    )
    assert "atomic_source_split" in {
        one.code for one in check_obligations((), [split_block], {"x": 0})
    }
    mixed_rule = Primitive(type="rule", role="rule", x_px=0, y_px=0, w_px=1, h_px=1, item_id="y")
    mixed_block = BuiltBlock(
        source_id="x",
        kind="ordered_rows",
        primitives=[mixed_rule],
        boxes={"title": (0, 0, 1, 1), "tracklist": (0, 0, 1, 2)},
        height=2,
    )
    assert "atomic_source_mixed" in {
        one.code for one in check_obligations((), [mixed_block], {"x": 0})
    }


def test_a_tiny_picture_never_upscales_past_its_native_pixels() -> None:
    _, contract, preview, style = loaded(RECORD)
    release = next(one for one in preview.input.sources if one.id == "release_blonde")
    picture = release.picture
    assert picture is not None
    tiny_facts = picture.facts.model_copy(
        update={
            "capacity": picture.facts.capacity.model_copy(
                update={"px_w": 24, "px_h": 24, "aspect_label": "1:1"}
            )
        }
    )
    tiny = release.model_copy(update={"picture": picture.model_copy(update={"facts": tiny_facts})})
    input_ = preview.input.model_copy(
        update={
            "constraints": preview.input.constraints.model_copy(
                update={
                    "allowed_capabilities": ("tracklist",),
                    "required_capabilities": (),
                    "optional": (),
                    "require": (),
                    "palette_from": None,
                }
            ),
            "sources": (tiny,),
        }
    )
    result = compose_section(style, contract, input_, "a4", page_id="record_room")
    assert not result.refused and result.plan is not None
    drawn = next(one for one in result.plan.pages[0].primitives if one.type == "picture")
    assert drawn.w_px <= 24 and drawn.h_px <= 24
    assert drawn.picture_scale is not None
    assert drawn.picture_scale.factor is not None
    assert drawn.picture_scale.factor <= 1.0
