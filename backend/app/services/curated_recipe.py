"""Freezing and reading a stored edition's ReplayRecipe v1 (no second digest owner).

The recipe wraps the existing CompositionIdentity v1 and holds only digest references plus
the non-secret frozen inputs the pure editorial recomposition needs. Item bodies and source
configs stay in their stored rows; replay reads only rows named by the recipe.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from app.curated.contracts.canonical import json_digest
from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.composition_identity import (
    PictureFactMaterial,
    RenditionMaterial,
    build_editorial_identity,
)
from app.curated.contracts.edition_replay import (
    EditionTrigger,
    RecipeDesk,
    RecipeEditionIdentity,
    RecipeEditorial,
    RecipeFeatured,
    RecipeHistory,
    RecipeMaterial,
    RecipeProfile,
    RecipeRenditionBinding,
    RecipeSource,
    ReplayRecipe,
    recipe_digest,
)
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style
from app.repositories.curated_history import CuratedMemory
from app.repositories.edition_pool import PoolCandidate
from app.repositories.edition_sources import Source
from app.repositories.editions import Profile
from app.repositories.paper_section_choices import DeskChoice
from app.services.edition_pictures import MEDIA_TYPE as RENDITION_MEDIA_TYPE
from app.services.edition_pictures import TRANSFORM as RENDITION_TRANSFORM


def edition_trigger(value: str) -> EditionTrigger:
    if value == "schedule":
        return "schedule"
    if value == "manual":
        return "manual"
    if value == "catchup":
        return "catchup"
    raise ValueError("a stored edition trigger is schedule, manual or catchup")


def engine_revision_for_publish() -> str | None:
    """The deploy/config fixed build revision; unset means typed unavailable on recipe replay."""
    try:
        from app.config import load_settings

        return load_settings().engine_revision
    except Exception:
        return None


def iso_utc(value: datetime | date | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        normalized = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
        return normalized.isoformat().replace("+00:00", "Z")
    return value.isoformat()


def sha256_prefixed(value: object) -> str:
    return json_digest(value)[0]


def hex_digest(value: bytes | bytearray | memoryview | str) -> str:
    if isinstance(value, str):
        return value
    return bytes(value).hex()


def material_version_digest(
    *,
    item_id: object,
    item_version_id: object,
    source_id: object,
    kind: object,
    title: object,
    url: object,
    canonical_url: object,
    published_at: object,
    first_seen_at: object,
    payload: object,
    content_hash: str,
    content_hash_version: int,
) -> str:
    """One canonical digest over the stored item-version row a material ref names."""
    return sha256_prefixed(
        {
            "item_id": str(item_id),
            "item_version_id": str(item_version_id),
            "source_id": str(source_id),
            "kind": str(kind),
            "title": title,
            "url": url,
            "canonical_url": canonical_url,
            "published_at": iso_utc(published_at)
            if isinstance(published_at, datetime)
            else published_at,
            "first_seen_at": iso_utc(first_seen_at)
            if isinstance(first_seen_at, datetime)
            else first_seen_at,
            "payload": payload,
            "content_hash": content_hash,
            "content_hash_version": int(content_hash_version),
        }
    )


def material_from_candidate(candidate: PoolCandidate) -> RecipeMaterial:
    ref = candidate.ref
    content_hash = hex_digest(candidate.content_hash)
    content_hash_version = int(candidate.content_hash_version)
    return RecipeMaterial(
        item_version_id=str(ref.item_version_id),
        item_id=str(ref.item_id),
        source_id=str(candidate.source_id),
        content_hash=content_hash,
        content_hash_version=content_hash_version,
        version_digest=material_version_digest(
            item_id=ref.item_id,
            item_version_id=ref.item_version_id,
            source_id=candidate.source_id,
            kind=candidate.item_type,
            title=candidate.title,
            url=candidate.url,
            canonical_url=ref.canonical_url,
            published_at=ref.published_at,
            first_seen_at=ref.first_seen_at,
            payload=candidate.payload,
            content_hash=content_hash,
            content_hash_version=content_hash_version,
        ),
        kind=candidate.item_type,
    )


def picture_facts_from_facts(
    facts: Mapping[str, ItemFacts],
) -> tuple[PictureFactMaterial, ...]:
    found: list[PictureFactMaterial] = []
    for item in facts.values():
        picture = item.picture
        if picture is None:
            continue
        url = (picture.url or "").strip()
        if not url:
            continue
        record = picture.facts
        found.append(
            PictureFactMaterial(
                address_sha256=hashlib.sha256(url.encode("utf-8")).hexdigest(),
                facts_version=SCHEMA_VERSION,
                content_digest=record.content_hash or "",
                facts_digest=sha256_prefixed(record.model_dump(mode="json")),
            )
        )
    found.sort(key=lambda one: one.address_sha256)
    return tuple(found)


def renditions_from_rows(
    rows: Sequence[Mapping[str, object]],
) -> tuple[RenditionMaterial, ...] | None:
    if not rows:
        return None
    return tuple(
        sorted(
            (
                RenditionMaterial(
                    digest=str(row["digest"]),
                    source_digest=str(row["source_digest"]),
                    input_digest=str(row["input_digest"]),
                    transform=str(row["transform"]),
                )
                for row in rows
            ),
            key=lambda one: one.digest,
        )
    )


def recipe_sources(sources: Sequence[Source]) -> tuple[RecipeSource, ...]:
    return tuple(
        RecipeSource(
            source_id=str(source.source_id),
            name=source.name,
            alias=source.alias,
            priority=source.priority,
            tags=tuple(source.tags),
            plugin_id=source.plugin_id,
            desk=source.desk,
            treatment=source.treatment,
            stated_name=source.stated_name,
        )
        for source in sources
    )


def recipe_desks(desks: Sequence[DeskChoice]) -> tuple[RecipeDesk, ...]:
    return tuple(
        RecipeDesk(
            desk_id=choice.desk_id,
            room=choice.room,
            hidden=choice.hidden,
            position=choice.position,
            name=choice.name,
            parent_desk_id=choice.parent_desk_id,
            cloth=choice.cloth,
        )
        for choice in desks
    )


def recipe_history(history: CuratedMemory) -> RecipeHistory:
    return RecipeHistory(
        featured=tuple(
            RecipeFeatured(item_id=item_id, local_date=day.isoformat())
            for item_id, day in sorted(history.featured.items())
        ),
        opened=tuple(sorted(history.opened)),
    )


@dataclass(frozen=True)
class EditorialRecipeBasis:
    """What one curated compose decided, kept in memory until publication freezes it."""

    style: Style
    profile: Profile
    sources: tuple[RecipeSource, ...]
    desks: tuple[RecipeDesk, ...]
    history: RecipeHistory
    topic_words: tuple[str, ...]
    pool: tuple[RecipeMaterial, ...]
    refused: tuple[RecipeMaterial, ...]
    config_digest: str
    picture_facts: tuple[PictureFactMaterial, ...]


def editorial_basis(
    *,
    style: Style,
    profile: Profile,
    sources: Sequence[Source],
    desks: Sequence[DeskChoice],
    history: CuratedMemory,
    topic_words: tuple[str, ...],
    pool: Sequence[PoolCandidate],
    refused: Sequence[PoolCandidate],
    configs: Mapping[uuid.UUID, Mapping[str, object]],
    facts: Mapping[str, ItemFacts],
) -> EditorialRecipeBasis:
    config_document = {
        str(source_id): dict(config) for source_id, config in sorted(configs.items(), key=str)
    }
    return EditorialRecipeBasis(
        style=style,
        profile=profile,
        sources=recipe_sources(sources),
        desks=recipe_desks(desks),
        history=recipe_history(history),
        topic_words=tuple(topic_words),
        pool=tuple(material_from_candidate(candidate) for candidate in pool),
        refused=tuple(material_from_candidate(candidate) for candidate in refused),
        config_digest=sha256_prefixed(config_document),
        picture_facts=picture_facts_from_facts(facts),
    )


def editorial_identity_args(
    basis_parts: RecipeEditorial, picture_facts: Sequence[PictureFactMaterial]
) -> dict[str, Any]:
    sources_doc = [source.model_dump(mode="json") for source in basis_parts.sources]
    desks_doc = [desk.model_dump(mode="json") for desk in basis_parts.desks]
    history_doc = basis_parts.history.model_dump(mode="json")
    pool_doc = [material.model_dump(mode="json") for material in basis_parts.pool]
    refused_doc = [material.model_dump(mode="json") for material in basis_parts.refused]
    words = basis_parts.topic_words
    return {
        "profile_id": basis_parts.profile.id,
        "config_digest": basis_parts.config_digest,
        "sources_digest": sha256_prefixed(sources_doc),
        "desks": tuple(desk.desk_id for desk in basis_parts.desks),
        "desks_digest": sha256_prefixed(desks_doc),
        "history_digest": sha256_prefixed(history_doc),
        "pool_digest": sha256_prefixed(pool_doc),
        "refused_digest": sha256_prefixed(refused_doc),
        "topic_style": ",".join(words) if words else None,
        "picture_facts": tuple(picture_facts),
    }


def _recipe_edition_identity(
    *,
    edition_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int,
    local_date: date,
    composed_at: datetime,
    trigger: EditionTrigger,
    scheduled_slot: datetime | None,
    pinned_timezone: str | None,
) -> RecipeEditionIdentity:
    return RecipeEditionIdentity(
        edition_id=str(edition_id),
        paper_id=str(paper_id),
        number=number,
        local_date=local_date.isoformat(),
        composed_at=str(iso_utc(composed_at)),
        trigger=trigger,
        scheduled_slot=iso_utc(scheduled_slot),
        pinned_timezone=pinned_timezone,
    )


def build_editorial_recipe(
    basis: EditorialRecipeBasis,
    *,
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
    renditions: Sequence[Mapping[str, object]],
    rendition_bindings: Sequence[RecipeRenditionBinding] | None = None,
    engine_revision: str | None,
) -> ReplayRecipe:
    """Build one frozen ReplayRecipe v1 around the shared CompositionIdentity digest."""
    editorial = RecipeEditorial(
        profile=RecipeProfile(
            id=str(basis.profile.id),
            name=basis.profile.name,
            schedule=dict(basis.profile.schedule),
        ),
        sources=basis.sources,
        desks=basis.desks,
        history=basis.history,
        topic_words=basis.topic_words,
        pool=basis.pool,
        refused=basis.refused,
        config_digest=basis.config_digest,
    )
    identity_args = editorial_identity_args(editorial, basis.picture_facts)
    identity = build_editorial_identity(
        basis.style,
        **identity_args,
        renditions=renditions_from_rows(renditions),
        base_style=basis.style.name,
        engine_revision=engine_revision,
    )
    body: dict[str, Any] = {
        "recipe_version": 1,
        "identity": identity.model_dump(mode="json"),
        "lineage": {"kind": "original"},
        "edition_identity": _recipe_edition_identity(
            edition_id=edition_id,
            paper_id=paper_id,
            number=number,
            local_date=local_date,
            composed_at=composed_at,
            trigger=trigger,
            scheduled_slot=scheduled_slot,
            pinned_timezone=pinned_timezone,
        ).model_dump(mode="json"),
        "editorial": editorial.model_dump(mode="json"),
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
    "RENDITION_MEDIA_TYPE",
    "RENDITION_TRANSFORM",
    "EditorialRecipeBasis",
    "build_editorial_recipe",
    "edition_trigger",
    "editorial_basis",
    "editorial_identity_args",
    "engine_revision_for_publish",
    "hex_digest",
    "iso_utc",
    "material_from_candidate",
    "material_version_digest",
    "picture_facts_from_facts",
    "recipe_desks",
    "recipe_history",
    "recipe_sources",
    "renditions_from_rows",
    "sha256_prefixed",
]
