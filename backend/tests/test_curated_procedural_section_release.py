"""Release Room section pack: V2 cleaner references, V3 form preferences, honest limits."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.curated.contracts.common import contrast_ratio
from app.curated.contracts.page_plan import PagePlan, Primitive
from app.curated.contracts.palette import palette as house_palette
from app.curated.contracts.picture_facts import of
from app.curated.contracts.procedural_section import SectionObligation
from app.curated.flow.section_engine import compose_section, compose_sections, resolve_section
from app.curated.flow.section_palette import derive_palette
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.services.reader_plan import reader_plan, slice_plan

RELEASE = PACKS / "release_room"


def loaded(pack: Path = RELEASE):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def texts(page) -> list[str]:
    out: list[str] = []
    for primitive in page.primitives:
        if primitive.type in ("text", "rows"):
            out.extend(line.text for line in primitive.lines)
    return out


def non_colophon_texts(page) -> list[str]:
    return [
        line.text
        for one in page.primitives
        if not (one.group_id or "").endswith(":colophon") and one.type in ("text", "rows")
        for line in one.lines
    ]


def source_primitives(page, source_id: str) -> list[Primitive]:
    return [one for one in page.primitives if one.item_id == source_id]


def selected_input(preview, offer_id: str, emphasis: str | None = None):
    constraints = preview.input.constraints.model_copy(
        update={"assignments": (offer_id,), "featured_source": offer_id}
    )
    update = {"constraints": constraints}
    if emphasis is not None:
        update["intent"] = preview.input.intent.model_copy(update={"emphasis": emphasis})
    return preview.input.model_copy(update=update)


def test_release_room_loads_as_data_only_section_with_both_v2_references() -> None:
    manifest, contract, preview, style = loaded()
    assert manifest.id == "release_room"
    assert manifest.kind == "section"
    assert manifest.provides == ("section:release_room",)
    assert manifest.schema_version == "15"
    assert contract.schema_version == "15"
    assert style.name == "release_room"
    assert style.pack is not None and style.pack.id == "release_room"
    assert len(style.pack.digest) == 64
    assert manifest.assets == () and manifest.fonts == () and manifest.licences == ()
    assert contract.allow_cutout is False
    assert set(contract.emphasis_forms) >= {"quiet", "stylized", "ripped"}
    assert preview.frames == ("a4", "phone")
    assert [one.kind for one in preview.input.sources] == ["release", "release"]
    offers = {one.id: one for one in preview.input.sources}
    assert set(offers) == {"release_blonde", "release_graduation"}
    assert "Frank Ocean" in offers["release_blonde"].facts.meta
    assert "Kanye West" in offers["release_graduation"].facts.meta
    assert offers["release_blonde"].facts.title == "Blonde"
    assert offers["release_graduation"].facts.title == "Graduation"
    assert offers["release_blonde"].facts.rows_complete
    assert offers["release_graduation"].facts.rows_complete
    assert len(offers["release_blonde"].facts.rows) == 17
    assert len(offers["release_graduation"].facts.rows) == 13
    for offer in offers.values():
        assert offer.picture is not None
        assert of(offer.picture).content_hash
        assert offer.credit is not None
        assert "synthetic" in offer.credit.lower()
        assert "no third-party artwork" in offer.credit.lower()
        assert offer.picture.credit == offer.credit
        assert offer.picture.caption is not None
        assert "synthetic" in offer.picture.caption.lower()
        assert offer.picture.url is not None
        assert offer.picture.url.startswith("https://images.example.com/release_room/")
    preview_text = (RELEASE / "preview.json").read_text().lower()
    assert "mzstatic" not in preview_text and "dzcdn" not in preview_text
    files = [one.suffix for one in RELEASE.iterdir() if one.is_file()]
    assert set(files) <= {".json", ".md"}


def test_default_release_room_preview_is_fitted_release_only_and_reader_projected() -> None:
    _manifest, contract, preview, style = loaded()
    results = compose_sections(
        style, contract, preview.input, frames=preview.frames, page_id="release_room"
    )
    for frame_id, result in results.items():
        assert not result.refused and result.plan is not None
        assert result.form == "essay_lead"
        plan = result.plan
        PagePlan.model_validate(plan.model_dump(mode="json"))
        frame = next(one for one in style.frames if one.frame_id == frame_id)
        page = plan.pages[0]
        bottom = frame.height_px - frame.margin_bottom_px
        right = frame.width_px - frame.margin_right_px
        for primitive in page.primitives:
            assert primitive.x_px >= frame.margin_left_px
            assert primitive.x_px + primitive.w_px <= right
            assert primitive.y_px >= frame.margin_top_px
            assert primitive.y_px + primitive.h_px <= bottom
            if primitive.type == "text":
                assert primitive.size_px is not None
                assert primitive.size_px >= style.tokens.furniture_floor_px
                colour = {
                    "ink": plan.palette.ink,
                    "accent": plan.palette.accent,
                    "soft": plan.palette.soft,
                }[primitive.tone]
                assert contrast_ratio(colour, plan.palette.paper) >= 4.5
        joined = " ".join(texts(page))
        assert "Release Room" in joined
        assert "Frank Ocean" in joined and "Blonde" in joined
        assert "Kanye West" not in joined
        track_rows = [
            one for one in page.primitives if one.type == "rows" and one.item_id == "release_blonde"
        ]
        assert track_rows
        rows_text = " ".join(line.text for one in track_rows for line in one.lines)
        expected = " ".join(
            f"{number:02d} {row}"
            for number, row in enumerate(preview.input.sources[0].facts.rows, start=1)
        )
        assert " ".join(rows_text.split()) == " ".join(expected.split())
        assert all(
            line.tail is None and line.tail_w_px == 0
            for one in page.primitives
            if one.lines
            for line in one.lines
        )
        assert {one.item_id for one in page.primitives if one.item_id} == {"release_blonde"}
        assert not any(
            one.type in ("shape", "rule") or one.blend is not None or one.filter is not None
            for one in page.primitives
        )
        assert all(one.clip is None for one in page.primitives)
        colophon = [
            one for one in page.primitives if one.group_id == f"section:{preview.input.id}:colophon"
        ]
        colophon_text = " ".join(line.text for one in colophon if one.lines for line in one.lines)
        assert preview.input.name in colophon_text
        assert "arranged" in colophon_text
        assert "essay_lead" in colophon_text
        assert "release_blonde" in colophon_text
        assert str(preview.input.seed) in colophon_text
        source = preview.input.sources[0]
        assert source.picture is not None
        digest = of(source.picture).content_hash
        assert digest is not None and digest[:16] in colophon_text
        chosen = next(one for one in result.reasons if one.code == "form_chosen")
        assert chosen.params["form"] == result.form
        projected = reader_plan(plan.model_dump(mode="json"))
        assert projected["pages"][0]["primitives"]
        sliced = slice_plan(projected, 1)
        assert sliced is not None and sliced["page_count"] == 1


def test_v2_references_and_v3_expression_keys_compose_data_only() -> None:
    _manifest, contract, preview, style = loaded()
    forms = {"quiet": "essay_lead", "stylized": "plate_hero", "ripped": "band_hero"}
    plans: dict[tuple[str, str], str] = {}
    for offer_id in ("release_blonde", "release_graduation"):
        offer = next(one for one in preview.input.sources if one.id == offer_id)
        for emphasis, form in forms.items():
            changed = selected_input(preview, offer_id, emphasis)
            assert resolve_section(contract, changed).status == "ok"
            for frame_id in ("a4", "phone"):
                result = compose_section(style, contract, changed, frame_id, page_id="release_room")
                assert not result.refused and result.plan is not None
                assert result.form == form
                page = result.plan.pages[0]
                assert page.slack_px >= 0
                assert {one.item_id for one in page.primitives if one.item_id} == {offer_id}
                joined = " ".join(texts(page))
                assert (offer.facts.title or "") in joined
                track_rows = [
                    one for one in page.primitives if one.type == "rows" and one.item_id == offer_id
                ]
                rows_text = " ".join(line.text for one in track_rows for line in one.lines)
                expected = " ".join(
                    f"{number:02d} {row}" for number, row in enumerate(offer.facts.rows, start=1)
                )
                assert " ".join(rows_text.split()) == " ".join(expected.split())
                if frame_id == "a4":
                    plans[(offer_id, emphasis)] = result.plan.model_dump_json()
    assert len(set(plans.values())) == 6
    assert plans[("release_blonde", "quiet")] != plans[("release_graduation", "quiet")]
    assert plans[("release_blonde", "quiet")] != plans[("release_blonde", "stylized")]


def test_palette_is_derived_contrast_safe_tunable_and_falls_back_honestly() -> None:
    _manifest, contract, preview, style = loaded()
    offers = {one.id: one for one in preview.input.sources}
    for offer_id, offer in offers.items():
        picture = offer.picture
        assert picture is not None
        result = derive_palette(style, contract.palette_targets, offer, "featured_image")
        assert result.source == offer_id
        assert result.digest == of(picture).content_hash
        assert result.fallback_cause is None
        for role, target in (
            ("ink", contract.palette_targets.ink),
            ("soft", contract.palette_targets.soft),
            ("accent", contract.palette_targets.accent),
        ):
            ratio = contrast_ratio(getattr(result.palette, role), result.palette.paper)
            assert ratio >= target
        codes = {one.code for one in result.reasons}
        assert {"source_selected", "derived", "role_contrast"} <= codes
    blonde = offers["release_blonde"]
    baseline = derive_palette(style, contract.palette_targets, blonde, "featured_image")
    tuned_targets = contract.palette_targets.model_copy(update={"paper_tint": 0.12})
    tuned = derive_palette(style, tuned_targets, blonde, "featured_image")
    assert tuned.fallback_cause is None
    assert tuned.palette.paper != baseline.palette.paper
    assert contrast_ratio(tuned.palette.ink, tuned.palette.paper) >= tuned_targets.ink

    picture = blonde.picture
    assert picture is not None
    no_palette = blonde.model_copy(
        update={
            "picture": picture.model_copy(
                update={"facts": picture.facts.model_copy(update={"palette": None})}
            )
        }
    )
    fallback = derive_palette(style, contract.palette_targets, no_palette, "featured_image")
    assert fallback.fallback_cause == "no_picture_palette"
    assert fallback.palette == house_palette(style)
    assert any(one.code == "fallback" for one in fallback.reasons)

    no_digest = blonde.model_copy(
        update={
            "picture": picture.model_copy(
                update={"facts": picture.facts.model_copy(update={"content_hash": None})}
            )
        }
    )
    unbound = derive_palette(style, contract.palette_targets, no_digest, "featured_image")
    assert unbound.fallback_cause == "unmeasured_content_hash"
    assert unbound.palette == house_palette(style)

    impossible = contract.palette_targets.model_copy(update={"ink": 21.0})
    unmet = derive_palette(style, impossible, blonde, "featured_image")
    assert unmet.fallback_cause == "ink_contrast_unmet"
    assert unmet.palette == house_palette(style)


def test_seed_form_data_edits_and_obligations_hold_only_on_measured_fit() -> None:
    _manifest, contract, preview, style = loaded()
    first = compose_section(style, contract, preview.input, "a4", page_id="release_room")
    same = compose_section(style, contract, preview.input, "a4", page_id="release_room")
    assert first.plan is not None and same.plan is not None
    assert first.plan.model_dump_json() == same.plan.model_dump_json()
    changed = preview.input.model_copy(update={"seed": preview.input.seed + 1})
    other = compose_section(style, contract, changed, "a4", page_id="release_room")
    assert other.plan is not None
    assert other.plan.model_dump_json() != first.plan.model_dump_json()
    assert non_colophon_texts(first.plan.pages[0]) == non_colophon_texts(other.plan.pages[0])
    assert first.plan.palette == other.plan.palette
    assert any(one.code == "seed_applied" for one in other.reasons)

    impossible = contract.model_copy(
        update={
            "obligations": (
                SectionObligation(
                    code="before", a="ordered_rows:credit", b="ordered_rows:tracklist"
                ),
            )
        }
    )
    refused = compose_section(style, impossible, preview.input, "a4", page_id="release_room")
    assert refused.refused and refused.plan is None
    assert any(one.code == "obligation_violated" for one in refused.reasons)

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
    refused_missing = compose_section(
        style, unresolved, preview.input, "a4", page_id="release_room"
    )
    assert refused_missing.refused
    assert any(one.code == "obligation_unresolved" for one in refused_missing.reasons)

    protected = preview.input.model_copy(
        update={
            "constraints": preview.input.constraints.model_copy(
                update={"optional": ("release_blonde",)}
            )
        }
    )
    protected_result = compose_section(style, contract, protected, "a4", page_id="release_room")
    assert protected_result.refused
    assert any(one.code == "optional_protected" for one in protected_result.reasons)

    missing_capability = preview.input.model_copy(
        update={
            "constraints": preview.input.constraints.model_copy(
                update={"required_capabilities": ("image",)}
            )
        }
    )
    missing = resolve_section(contract, missing_capability)
    assert missing.status == "refused"
    assert any(one.code == "capability_missing" for one in missing.reasons)


def test_release_room_json_edits_change_the_paper_without_code(tmp_path: Path) -> None:
    target = tmp_path / "release_room"
    shutil.copytree(RELEASE, target)
    _manifest, contract, preview, style = loaded(target)
    before = compose_section(style, contract, preview.input, "a4", page_id="release_room")
    section = json.loads((target / "section.json").read_text())
    section["emphasis_forms"]["quiet"] = ["plate_hero", "essay_lead"]
    section["palette_targets"]["paper_tint"] = 0.12
    (target / "section.json").write_text(json.dumps(section, indent=2) + "\n")
    manifest2, contract2, preview2 = read_section_pack(target)
    style2 = pack_style(target)
    after = compose_section(style2, contract2, preview2.input, "a4", page_id="release_room")
    assert before.plan is not None and after.plan is not None
    assert before.form == "essay_lead" and after.form == "plate_hero"
    assert before.plan.palette.paper != after.plan.palette.paper
    assert non_colophon_texts(before.plan.pages[0]) == non_colophon_texts(after.plan.pages[0])
    assert manifest2.id == "release_room"
    assert style2.pack is not None and style.pack is not None
    assert style2.pack.digest != style.pack.digest
