"""CompositionIdentity v1 + preview ReplayReceipt v1 witnesses."""

from __future__ import annotations

import json
import shutil
import socket
from pathlib import Path

from app.curated.contracts.composition_identity import (
    CHECK_NAMES,
    CompositionIdentity,
    ReplayReason,
    identity_body_digest,
)
from app.curated.contracts.presentation import presentation_digest
from app.curated.flow.section_receipt import preview_receipt
from app.curated.identity import build_section_identity
from app.curated.style_packs import PACKS, pack_style, read_section_pack


def _loaded(pack: Path):
    manifest, contract, preview = read_section_pack(pack)
    return manifest, contract, preview, pack_style(pack)


def _edit(path: Path, change) -> None:
    doc = json.loads(path.read_text())
    change(doc)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def _clone(tmp_path: Path, pid: str) -> Path:
    target = tmp_path / pid
    shutil.copytree(PACKS / pid, target)
    return target


def test_identity_digest_is_one_owned_closed_body_without_raw_material_urls() -> None:
    _m, contract, preview, style = _loaded(PACKS / "release_room")
    identity = build_section_identity(style, contract, preview.input)
    assert isinstance(identity, CompositionIdentity)
    assert identity.identity_version == 1
    assert identity.composition_kind == "section"
    assert identity.identity_digest == identity_body_digest(identity)
    assert identity.style.base_style_digest.startswith("sha256:")
    assert identity.style.merged_style_digest.startswith("sha256:")
    assert identity.style.pack is not None
    assert len(identity.style.pack.digest) == 64
    assert identity.style.pack.presentation_digest.startswith("sha256:")
    assert identity.presentation.presentation_digest == presentation_digest(
        style.presentation, contract.presentation
    )
    assert identity.presentation.words_digest.startswith("sha256:")
    section = identity.composition.section
    assert section is not None and section.section_id == "release_room"
    assert section.sheet == "release_quiet_sheet" and section.seed == preview.input.seed
    assert identity.materials.renditions is None
    assert len(identity.materials.picture_facts) == 1
    assert len(identity.materials.picture_facts[0].address_sha256) == 64
    assert identity.engine.plan_schema_version == 16
    assert identity.engine.renderer_version == "page-plan/16"
    dumped = identity.model_dump_json()
    assert "owned-fixtures.thedailytea.invalid" not in dumped
    assert "Harbour Bell" not in dumped


def test_preview_receipt_matches_and_skips_unstored_artifacts_without_network(monkeypatch) -> None:
    def refuse(*args, **kwargs):
        raise AssertionError("preview receipt must never open a network socket")

    monkeypatch.setattr(socket, "socket", refuse)
    _m, contract, preview, style = _loaded(PACKS / "release_room")
    first = preview_receipt(style, contract, preview.input)
    second = preview_receipt(style, contract, preview.input)
    assert first.model_dump_json() == second.model_dump_json()
    assert first.level == "recipe" and first.status == "match" and first.complete is True
    assert first.recipe_recorded is True
    assert first.scope.layout_ran == "replay"
    assert tuple(check.name for check in first.checks) == CHECK_NAMES
    skipped = {check.name for check in first.checks if check.state == "skipped"}
    assert {"wire", "manifest", "assets", "inclusions", "shipped"} <= skipped
    assert [reason.code for reason in first.reasons] == ["scope_unstored_preview"]
    identity = build_section_identity(style, contract, preview.input)
    assert first.identity_digest == identity.identity_digest


def test_data_only_edits_diverge_with_named_codes_and_presentation_o_u_flip(
    tmp_path: Path, monkeypatch
) -> None:
    _m, contract, preview, style = _loaded(PACKS / "release_room")
    expected = build_section_identity(style, contract, preview.input)
    expected_plan = expected_receipt_plan(style, contract, preview)
    clone = _clone(tmp_path / "pres", "release_room")
    _edit(
        clone / "presentation.json",
        lambda doc: next(iter(doc["presentation"]["recipes"]["palette_rail"].values())).update(
            {"chip_gap_px": 0}
        ),
    )
    _m2, c2, pv2, s2 = _loaded(clone)
    diverged = preview_receipt(
        s2,
        c2,
        pv2.input,
        expected=expected,
        expected_plan_digest=expected_plan,
    )
    assert diverged.status == "diverged"
    codes = {reason.code for reason in diverged.reasons}
    assert "presentation_digest_differs" in codes
    assert "identity_digest_differs" in codes
    assert "plan_differs" in codes
    assert diverged.identity_digest != expected.identity_digest
    token_clone = _clone(tmp_path / "tok", "release_room")
    _edit(
        token_clone / "tokens.json",
        lambda doc: doc["type"]["sheet-meta"]["a4"].update({"size_px": 14}),
    )
    _m3, c3, pv3, s3 = _loaded(token_clone)
    token_diverged = preview_receipt(s3, c3, pv3.input, expected=expected)
    token_codes = {reason.code for reason in token_diverged.reasons}
    assert "style_digest_differs" in token_codes
    assert "pack_digest_differs" in token_codes
    word_clone = _clone(tmp_path / "words", "release_room")
    _edit(
        word_clone / "words.json", lambda doc: doc["labels"].update({"section.masthead": "OTHER"})
    )
    _m4, c4, pv4, s4 = _loaded(word_clone)
    word_diverged = preview_receipt(s4, c4, pv4.input, expected=expected)
    assert "words_digest_differs" in {reason.code for reason in word_diverged.reasons}
    recipe = style.presentation.recipes.timeline["release_timeline"]
    flipped_recipe = recipe.model_copy(
        update={"undated": recipe.undated.model_copy(update={"mode": "tail"})}
    )
    recipes = style.presentation.recipes.model_copy(
        update={
            "timeline": {**style.presentation.recipes.timeline, "release_timeline": flipped_recipe}
        }
    )
    flipped = style.model_copy(
        update={"presentation": style.presentation.model_copy(update={"recipes": recipes})}
    )
    assert presentation_digest(flipped.presentation, contract.presentation) != presentation_digest(
        style.presentation, contract.presentation
    )
    o_u = preview_receipt(flipped, contract, preview.input, expected=expected)
    assert "presentation_digest_differs" in {reason.code for reason in o_u.reasons}


def expected_receipt_plan(style, contract, preview) -> str:
    from app.curated.flow.section_engine import compose_sections
    from app.services.artifact_contract import json_digest

    results = compose_sections(
        style, contract, preview.input, frames=("a4", "phone"), page_id=style.name
    )
    payload = {
        frame: result.plan.model_dump(mode="json")
        for frame, result in sorted(results.items())
        if result.plan is not None
    }
    return json_digest(payload)[0]


def test_receipt_vocabulary_and_params_are_closed_and_scalar() -> None:
    import pytest

    with pytest.raises(ValueError):
        ReplayReason.model_validate({"code": "bogus_code"})
    with pytest.raises(ValueError):
        ReplayReason.model_validate(
            {"code": "identity_digest_differs", "params": {"nested": {"a": 1}}}
        )


def test_preview_receipt_names_each_identity_comparison_difference(tmp_path: Path) -> None:
    _m, contract, preview, style = _loaded(PACKS / "release_room")
    expected = build_section_identity(style, contract, preview.input)
    engine = build_section_identity(style, contract, preview.input, engine_revision="rev-2")
    engine_receipt = preview_receipt(style, contract, preview.input, expected=engine)
    assert "engine_differs" in {reason.code for reason in engine_receipt.reasons}
    assert next(check for check in engine_receipt.checks if check.name == "engine").state == "fail"

    changed_contract = contract.model_copy(update={"allow_cutout": not contract.allow_cutout})
    contract_receipt = preview_receipt(style, changed_contract, preview.input, expected=expected)
    assert "contract_digest_differs" in {reason.code for reason in contract_receipt.reasons}
    assert (
        next(check for check in contract_receipt.checks if check.name == "sections").state == "fail"
    )

    clone = _clone(tmp_path, "release_room")
    _edit(
        clone / "preview.json",
        lambda doc: doc["input"]["sources"][0]["picture"]["facts"].update(
            {"content_hash": "0" * 64}
        ),
    )
    _m2, c2, pv2, s2 = _loaded(clone)
    facts_receipt = preview_receipt(s2, c2, pv2.input, expected=expected)
    assert "picture_facts_differs" in {reason.code for reason in facts_receipt.reasons}
    assert (
        next(check for check in facts_receipt.checks if check.name == "picture_facts").state
        == "fail"
    )

    editorial = expected.body()
    editorial["identity_digest"] = expected.identity_digest
    editorial["composition_kind"] = "editorial"
    editorial["composition"] = {
        "section": None,
        "editorial": {
            "profile_id": "front",
            "config_digest": "sha256:" + "0" * 64,
            "sources_digest": "sha256:" + "0" * 64,
            "desks": [],
            "history_digest": "sha256:" + "0" * 64,
            "pool_digest": "sha256:" + "0" * 64,
            "refused_digest": "sha256:" + "0" * 64,
        },
    }
    editorial_receipt = preview_receipt(
        style,
        contract,
        preview.input,
        expected=CompositionIdentity.model_validate(editorial),
    )
    assert "scope_editorial_only" in {reason.code for reason in editorial_receipt.reasons}
    assert (
        next(check for check in editorial_receipt.checks if check.name == "sections").state
        == "fail"
    )

    frame_clone = _clone(tmp_path / "frame", "release_room")
    _edit(
        frame_clone / "presentation.json",
        lambda doc: doc["presentation"]["sheets"]["release_quiet_sheet"]["frames"].pop("phone"),
    )
    _m3, c3, pv3, s3 = _loaded(frame_clone)
    unavailable = preview_receipt(s3, c3, pv3.input, frames=("phone",), expected=expected)
    assert unavailable.status == "unavailable" and unavailable.complete is False
    assert "presentation_unavailable" in {reason.code for reason in unavailable.reasons}
    assert next(check for check in unavailable.checks if check.name == "plan").state == "fail"
