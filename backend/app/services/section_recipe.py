"""Frozen section recipe shape, stored material rebuild and section row derivation."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.composition_identity import CompositionIdentity
from app.curated.contracts.edition_replay import (
    EditionTrigger,
    RecipeEditionIdentity,
    RecipeMaterial,
    RecipeRenditionBinding,
    RecipeSection,
    RecipeSectionOffer,
    RecipeSource,
    ReplayRecipe,
    recipe_digest,
)
from app.curated.contracts.procedural_section import (
    SectionComposerRecord,
    SectionInput,
    SectionOffer,
)
from app.curated.facts import FactsError, StoredVersion
from app.curated.facts.dividers import source_picture_posts
from app.curated.facts.material_offers import section_facts
from app.curated.facts.source_names import names_by_host
from app.curated.flow.section_result import Resolution, SectionResult
from app.repositories.edition_pool import PoolCandidate
from app.services.curated_facts import facts_with_memo
from app.services.curated_recipe import (
    iso_utc,
    material_from_candidate,
    material_version_digest,
    sha256_prefixed,
)
from app.services.picture_facts_resolve import with_stored_facts
from app.services.replay_materials import material_error
from thedailytea_sdk.manifest import PluginDeclarations


@dataclass(frozen=True)
class SectionMaterialIssue:
    code: str
    blocking: bool
    params: dict[str, str]


def recipe_offer_from_candidate(
    offer: SectionOffer, candidate: PoolCandidate
) -> RecipeSectionOffer:
    material = material_from_candidate(candidate)
    return RecipeSectionOffer(
        id=offer.id,
        kind=offer.kind,
        capabilities=offer.capabilities,
        priority=offer.priority,
        published_at=offer.published_at,
        source_key=offer.source_key,
        item_id=material.item_id,
        item_version_id=material.item_version_id,
        source_id=material.source_id,
        content_hash=material.content_hash,
        content_hash_version=material.content_hash_version,
        version_digest=material.version_digest,
        material_kind=material.kind,
    )


def recipe_material_from_offer(offer: RecipeSectionOffer) -> RecipeMaterial:
    return RecipeMaterial(
        item_version_id=offer.item_version_id,
        item_id=offer.item_id,
        source_id=offer.source_id,
        content_hash=offer.content_hash,
        content_hash_version=offer.content_hash_version,
        version_digest=offer.version_digest,
        kind=offer.material_kind,
    )


def _stored_version(
    offer: RecipeSectionOffer,
    row: Mapping[str, Any],
    source: RecipeSource | None,
    declarations: Mapping[str, PluginDeclarations] | None = None,
    frozen_picture_facts: Mapping[str, str] | None = None,
) -> StoredVersion:
    raw_payload = row.get("payload")
    payload: Mapping[str, Any] = raw_payload if isinstance(raw_payload, Mapping) else {}
    published = row.get("published_at")
    plugin_id = str(source.plugin_id or "") if source is not None else ""
    declared = (declarations or {}).get(plugin_id, PluginDeclarations())
    return StoredVersion(
        item_id=str(row["item_id"]),
        version_id=offer.item_version_id,
        source_id=offer.source_id,
        plugin_id=plugin_id,
        type=offer.material_kind,
        payload=with_stored_facts(payload, frozen=frozen_picture_facts),
        title=row.get("title") if isinstance(row.get("title"), str) else None,
        url=row.get("url") if isinstance(row.get("url"), str) else None,
        published_at=published if isinstance(published, datetime) else None,
        outlet=source.name if source is not None else None,
        stated_name=source.stated_name if source is not None else None,
        behaviours=declared.behaviours,
        facts_contract=declared.facts_contract,
        facts_capabilities=declared.facts_capabilities,
    )


def build_section_input(
    section: RecipeSection,
    rows: Mapping[str, Mapping[str, Any]],
    *,
    declarations: Mapping[str, PluginDeclarations] | None = None,
    frozen_picture_facts: Mapping[str, str] | None = None,
) -> tuple[SectionInput | None, tuple[SectionMaterialIssue, ...]]:
    sources = {source.source_id: source for source in section.sources}
    issues: list[SectionMaterialIssue] = []
    versions: list[StoredVersion] = []
    for offer in section.offers:
        row = rows.get(offer.item_version_id)
        if row is None:
            issues.append(
                SectionMaterialIssue(
                    "input_version_missing",
                    True,
                    {"item_version_id": offer.item_version_id},
                )
            )
            continue
        failure = material_error(recipe_material_from_offer(offer), row)
        if failure is not None:
            issues.append(
                SectionMaterialIssue(
                    str(failure.code),
                    False,
                    {"item_version_id": offer.item_version_id},
                )
            )
        source = sources.get(offer.source_id)
        if source is None:
            issues.append(
                SectionMaterialIssue(
                    "material_differs",
                    True,
                    {"item_version_id": offer.item_version_id, "scope": "source"},
                )
            )
            continue
        versions.append(_stored_version(offer, row, source, declarations, frozen_picture_facts))
    siblings = tuple(source.name for source in section.sources if source.name)
    source_pictures = source_picture_posts(versions)
    named_hosts = names_by_host(versions)
    facts_by_version = {}
    for version in versions:
        try:
            facts_by_version[version.version_id] = facts_with_memo(
                version,
                siblings=siblings,
                source_pictures=source_pictures,
                named_hosts=named_hosts,
            )
        except (FactsError, ValueError):
            issues.append(
                SectionMaterialIssue(
                    "material_differs",
                    True,
                    {"item_version_id": version.version_id, "scope": "facts"},
                )
            )
    offers: list[SectionOffer] = []
    for recipe_offer in section.offers:
        facts = facts_by_version.get(recipe_offer.item_version_id)
        if facts is None:
            continue
        if str(facts.item_id) != recipe_offer.item_id:
            issues.append(
                SectionMaterialIssue(
                    "material_differs",
                    True,
                    {"item_version_id": recipe_offer.item_version_id},
                )
            )
            continue
        offers.append(
            SectionOffer(
                id=recipe_offer.id,
                kind=recipe_offer.kind,
                capabilities=recipe_offer.capabilities,
                priority=recipe_offer.priority,
                facts=section_facts(facts),
                picture=facts.picture,
                credit=facts.picture.credit if facts.picture is not None else None,
                published_at=recipe_offer.published_at,
                source_key=recipe_offer.source_key,
                item_id=recipe_offer.item_id,
                item_version_id=recipe_offer.item_version_id,
            )
        )
    if not offers or any(issue.blocking for issue in issues):
        return None, tuple(issues)
    input_ = SectionInput.model_validate(
        {
            **section.input.model_dump(mode="json"),
            "sources": [offer.model_dump(mode="json") for offer in offers],
        }
    )
    return input_, tuple(issues)


def _printed_offer_ids(result: SectionResult) -> tuple[str, ...]:
    blocks = result.runs.get("blocks")
    if isinstance(blocks, list) and blocks:
        found: list[str] = []
        for block in blocks:
            source_id = str(getattr(block, "source_id", ""))
            if source_id and source_id not in found:
                found.append(source_id)
        return tuple(found)
    resolution = result.runs.get("resolution")
    if isinstance(resolution, Resolution) and result.runs.get("sheet") is not None:
        ordered = [
            offer.id
            for offer in resolution.ordered
            if resolution.forms.get(offer.id) == "ordered_rows"
        ]
        if len(ordered) == 1:
            return (ordered[0],)
    return ()


def _offer_reasons(
    result: SectionResult, offer_id: str, section_id: str
) -> list[dict[str, object]]:
    resolution = result.runs.get("resolution")
    if isinstance(resolution, Resolution):
        for reason in resolution.reasons:
            if reason.code == "capability_selected" and reason.params.get("source") == offer_id:
                return [reason.model_dump(mode="json")]
    return [
        {
            "kind": "section",
            "code": "capability_selected",
            "params": {"source": offer_id, "section": section_id},
        }
    ]


def section_rows(
    section: RecipeSection,
    input_: SectionInput,
    results: Mapping[str, SectionResult],
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    lead = next(iter(results.values()))
    offers = {offer.id: offer for offer in input_.sources}
    recipes = {offer.id: offer for offer in section.offers}
    rows: list[dict[str, object]] = []
    inclusions: list[dict[str, object]] = []
    seen: set[str] = set()
    for offer_id in _printed_offer_ids(lead):
        offer = offers.get(offer_id)
        recipe = recipes.get(offer_id)
        if offer is None or recipe is None or offer.item_version_id is None:
            continue
        if offer.item_version_id in seen:
            continue
        seen.add(offer.item_version_id)
        reasons = _offer_reasons(lead, offer_id, section.input.id)
        position = len(rows)
        rows.append(
            {
                "edition_id": edition_id,
                "user_id": user_id,
                "rundown_group": section.input.id,
                "position": position,
                "item_version_id": uuid.UUID(offer.item_version_id),
                "reasons": reasons,
            }
        )
        inclusions.append(
            {
                "item_version_id": offer.item_version_id,
                "item_id": recipe.item_id,
                "source_id": recipe.source_id,
                "group": section.input.id,
                "position": position,
                "reasons": reasons,
            }
        )
    return rows, inclusions


def section_composer_record(
    *, style: Any, input_: SectionInput, identity: CompositionIdentity
) -> SectionComposerRecord:
    part = identity.composition.section
    if part is None:
        raise ValueError("a section composer record needs a section identity")
    pack = style.pack
    return SectionComposerRecord(
        schema_version=SCHEMA_VERSION,
        section_id=input_.id,
        name=input_.name,
        style_name=style.name,
        style_version=style.version,
        pack_id=pack.id if pack is not None else None,
        pack_digest=pack.digest if pack is not None else None,
        contract_digest=part.contract_digest,
        offers_digest=part.offers_digest,
        identity_digest=identity.identity_digest,
    )


def build_section_recipe(
    *,
    section: RecipeSection,
    identity: CompositionIdentity,
    edition_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int,
    local_date: date,
    composed_at: datetime,
    trigger: EditionTrigger,
    scheduled_slot: datetime | None,
    pinned_timezone: str | None,
    frozen_layout: Mapping[str, object],
    frozen_sources: Mapping[str, object],
    rendition_bindings: Sequence[RecipeRenditionBinding] | None = None,
) -> ReplayRecipe:
    edition_identity = RecipeEditionIdentity(
        edition_id=str(edition_id),
        paper_id=str(paper_id),
        number=number,
        local_date=local_date.isoformat(),
        composed_at=str(iso_utc(composed_at)),
        trigger=trigger,
        scheduled_slot=iso_utc(scheduled_slot),
        pinned_timezone=pinned_timezone,
    )
    body: dict[str, Any] = {
        "recipe_version": 1,
        "identity": identity.model_dump(mode="json"),
        "lineage": {"kind": "original"},
        "edition_identity": edition_identity.model_dump(mode="json"),
        "editorial": None,
        "section": section.model_dump(mode="json"),
        "frozen_layout_digest": sha256_prefixed(dict(frozen_layout)),
        "frozen_sources_digest": sha256_prefixed(dict(frozen_sources)),
        "strategy": None,
        "strategy_input_digest": None,
        "proposal": None,
    }
    if rendition_bindings is not None:
        body["rendition_bindings"] = [one.model_dump(mode="json") for one in rendition_bindings]
    return ReplayRecipe.model_validate({**body, "recipe_digest": recipe_digest(body)})


__all__ = [
    "SectionMaterialIssue",
    "build_section_input",
    "build_section_recipe",
    "material_version_digest",
    "recipe_material_from_offer",
    "recipe_offer_from_candidate",
    "section_composer_record",
    "section_rows",
]
