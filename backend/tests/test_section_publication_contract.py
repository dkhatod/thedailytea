"""Pure contract witnesses for stored section publication and replay."""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.curated.contracts.composition_identity import identity_body_digest
from app.curated.contracts.edition_replay import (
    RecipeSection,
    RecipeSectionInput,
    RecipeSectionOffer,
    RecipeSource,
    ReplayRecipe,
    recipe_digest_of,
)
from app.curated.contracts.procedural_section import (
    SectionComposerRecord,
    SectionInput,
)
from app.curated.flow.section_engine import compose_sections
from app.curated.identity import build_section_identity
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.services.composer_record import ComposerBindingError, check_binding
from app.services.curated_recipe import sha256_prefixed
from app.services.section_recipe import build_section_recipe


def _loaded():
    manifest, contract, preview = read_section_pack(PACKS / "release_room")
    return manifest, contract, preview, pack_style(PACKS / "release_room")


def _record(identity_digest: str = "sha256:" + "a" * 64) -> SectionComposerRecord:
    _manifest, contract, preview, style = _loaded()
    identity = build_section_identity(style, contract, preview.input)
    part = identity.composition.section
    assert part is not None
    return SectionComposerRecord(
        section_id="release_room",
        name="Release Room",
        style_name=style.name,
        style_version=style.version,
        pack_id=style.pack.id if style.pack is not None else None,
        pack_digest=style.pack.digest if style.pack is not None else None,
        contract_digest=part.contract_digest,
        offers_digest=part.offers_digest,
        identity_digest=identity_digest,
    )


def test_section_offer_item_version_id_is_digest_safe_when_absent_and_binds_when_set() -> None:
    _manifest, contract, preview, style = _loaded()
    legacy = build_section_identity(style, contract, preview.input)
    explicitly_none = preview.input.model_copy(
        update={
            "sources": tuple(
                offer.model_copy(update={"item_version_id": None})
                for offer in preview.input.sources
            )
        }
    )
    assert build_section_identity(style, contract, explicitly_none) == legacy
    bound = preview.input.model_copy(
        update={
            "sources": tuple(
                offer.model_copy(update={"item_version_id": str(uuid4())})
                for offer in preview.input.sources
            )
        }
    )
    changed = build_section_identity(style, contract, bound)
    assert changed.composition.section is not None
    assert legacy.composition.section is not None
    assert changed.composition.section.offers_digest != legacy.composition.section.offers_digest
    assert changed.identity_digest != legacy.identity_digest
    assert changed.identity_digest == identity_body_digest(changed)


def test_section_composer_record_binding_accepts_closed_section_and_refuses_fake_records() -> None:
    record = _record()
    plans = {"a4": {"schema_version": "16"}}
    check_binding("curated/16", {"section": record.model_dump(mode="json")}, plans)
    with pytest.raises(ComposerBindingError):
        check_binding(
            "curated/16",
            {
                "editorial": {"schema_version": "16"},
                "section": record.model_dump(mode="json"),
            },
            plans,
        )
    with pytest.raises(ComposerBindingError):
        check_binding("curated/16", {"section": {"section_id": "release_room"}}, plans)
    with pytest.raises(ComposerBindingError):
        check_binding(
            "curated/16",
            {"section": {**record.model_dump(mode="json"), "extra": "no"}},
            plans,
        )
    with pytest.raises(ComposerBindingError):
        check_binding(
            "curated/16",
            {"section": record.model_dump(mode="json")},
            {"a4": {"schema_version": "15"}},
        )


def _section_and_input():
    _manifest, contract, preview, style = _loaded()
    offer = preview.input.sources[0]
    material_offer = RecipeSectionOffer(
        id=offer.id,
        kind=offer.kind,
        capabilities=offer.capabilities,
        priority=offer.priority,
        published_at=offer.published_at,
        source_key=offer.source_key,
        item_id=offer.item_id or "item-1",
        item_version_id=str(uuid4()),
        source_id=str(uuid4()),
        content_hash=hashlib.sha256(b"body").hexdigest(),
        content_hash_version=1,
        version_digest="sha256:" + "b" * 64,
        material_kind="article",
    )
    section = RecipeSection(
        input=RecipeSectionInput(
            id=preview.input.id,
            name=preview.input.name,
            date=preview.input.date,
            intent=preview.input.intent,
            mode=preview.input.mode,
            seed=preview.input.seed,
            constraints=preview.input.constraints,
            reading_order=preview.input.reading_order,
            form_preference=preview.input.form_preference,
            graph=preview.input.graph,
        ),
        sources=(
            RecipeSource(
                source_id=material_offer.source_id,
                name="Alpha",
                alias="alpha",
                priority=3,
            ),
        ),
        offers=(material_offer,),
    )
    input_ = SectionInput.model_validate(
        {
            **section.input.model_dump(mode="json"),
            "sources": [
                offer.model_copy(
                    update={"item_version_id": material_offer.item_version_id}
                ).model_dump(mode="json")
            ],
        }
    )
    identity = build_section_identity(style, contract, input_)
    return style, contract, preview, section, input_, identity


def test_section_recipe_roundtrips_digest_and_omits_optional_bindings() -> None:
    _style, _contract, _preview, section, _input, identity = _section_and_input()
    recipe = build_section_recipe(
        section=section,
        identity=identity,
        edition_id=uuid4(),
        paper_id=uuid4(),
        number=1,
        local_date=date(2026, 11, 13),
        composed_at=datetime(2026, 11, 14, 3, 30, tzinfo=UTC),
        trigger="manual",
        scheduled_slot=None,
        pinned_timezone="America/New_York",
        frozen_layout={"style": {"name": "release_room"}},
        frozen_sources={"alpha": {"name": "Alpha"}},
    )
    assert recipe.recipe_digest == recipe_digest_of(recipe)
    assert recipe.section == section
    assert recipe.rendition_bindings is None
    assert "rendition_bindings" not in recipe.body()
    assert (
        recipe.body()["section"]["offers"][0]["item_version_id"]
        == section.offers[0].item_version_id
    )
    assert recipe_digest_of(recipe) == recipe.recipe_digest
    tampered_section = section.model_copy(
        update={"input": section.input.model_copy(update={"seed": section.input.seed + 1})}
    )
    with pytest.raises(ValidationError):
        build_section_recipe(
            section=tampered_section,
            identity=identity,
            edition_id=uuid4(),
            paper_id=uuid4(),
            number=1,
            local_date=date(2026, 11, 13),
            composed_at=datetime(2026, 11, 14, 3, 30, tzinfo=UTC),
            trigger="manual",
            scheduled_slot=None,
            pinned_timezone=None,
            frozen_layout={},
            frozen_sources={},
        )


def test_section_compose_uses_real_edition_id_and_no_placeholder() -> None:
    _manifest, contract, preview, style = _loaded()
    edition_id = str(uuid4())
    results = compose_sections(
        style,
        contract,
        preview.input,
        frames=("a4",),
        page_id=style.name,
        edition_id=edition_id,
    )
    plan = results["a4"].plan
    assert plan is not None and plan.edition_id == edition_id
    default = compose_sections(style, contract, preview.input, frames=("a4",), page_id=style.name)
    assert default["a4"].plan is not None
    assert default["a4"].plan.edition_id == style.name
    root = Path(__file__).resolve().parents[2]
    for relative in (
        "backend/app/curated/flow/section_engine.py",
        "backend/app/curated/flow/section_sheet.py",
    ):
        assert "section-{input_.id}" not in (root / relative).read_text()


def test_old_editorial_recipe_body_keeps_shape_without_section_key() -> None:
    from app.curated.contracts.edition_replay import (
        RecipeEditionIdentity,
        RecipeEditorial,
        RecipeHistory,
        RecipeProfile,
    )
    from app.curated.identity import build_editorial_identity

    _manifest, _contract, _preview, style = _loaded()
    editorial_identity = build_editorial_identity(
        style,
        profile_id="front",
        config_digest=sha256_prefixed({}),
        sources_digest=sha256_prefixed({}),
        desks=(),
        desks_digest=None,
        history_digest=sha256_prefixed({}),
        pool_digest=sha256_prefixed({}),
        refused_digest=sha256_prefixed({}),
        topic_style=None,
        picture_facts=(),
        renditions=None,
        base_style="magazine",
        engine_revision=None,
    )
    body = {
        "recipe_version": 1,
        "identity": editorial_identity.model_dump(mode="json"),
        "lineage": {"kind": "original"},
        "edition_identity": RecipeEditionIdentity(
            edition_id=str(uuid4()),
            paper_id=str(uuid4()),
            number=1,
            local_date="2026-11-13",
            composed_at="2026-11-14T03:30:00Z",
            trigger="manual",
        ).model_dump(mode="json"),
        "editorial": RecipeEditorial(
            profile=RecipeProfile(id=str(uuid4()), name="Paper", schedule={}),
            sources=(),
            desks=(),
            history=RecipeHistory(),
            pool=(),
            refused=(),
            config_digest=sha256_prefixed({}),
        ).model_dump(mode="json"),
        "frozen_layout_digest": sha256_prefixed({"style": "a"}),
        "frozen_sources_digest": sha256_prefixed({"alpha": "b"}),
        "strategy": None,
        "strategy_input_digest": None,
        "proposal": None,
    }
    recipe = ReplayRecipe.model_validate({**body, "recipe_digest": sha256_prefixed(body)})
    assert recipe.body() == body
    assert "section" not in recipe.body()
    assert "rendition_bindings" not in recipe.body()
    assert recipe_digest_of(recipe) == recipe.recipe_digest
