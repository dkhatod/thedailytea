"""Dynamic plugin material kinds, capability routing, degradation and no-upscale proofs."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from app.curated.contracts.procedural_section import (
    SectionConstraints,
    SectionFacts,
    SectionInput,
    SectionOffer,
    SectionRequirement,
)
from app.curated.flow.procedural_section import compose_section, resolve_section
from app.curated.flow.section_result import Resolution, SectionResult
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
        "procedural_section.py",
    ):
        text = (flow / name).read_text(encoding="utf-8")
        assert "offer.kind ==" not in text
        assert "offer.kind in" not in text
        for closed in ('"release"', '"article"', '"events"'):
            assert closed not in text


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
