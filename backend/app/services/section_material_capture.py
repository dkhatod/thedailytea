"""Owner-scoped paper material capture and deterministic routing for section publication."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import FormPredicate
from app.curated.contracts.paper_sections import PaperSectionConfig, RoutingForecast
from app.curated.contracts.plugin_facts import (
    FACTS_CONTRACT_VERSION,
    DeclaredFactsError,
    validate_payload_facts,
)
from app.curated.contracts.procedural_section import SectionOffer
from app.curated.contracts.style import Style
from app.curated.facts import FactsError, StoredVersion
from app.curated.facts.material_offers import offer_from_declared, offer_from_facts
from app.curated.flow.section_routing import route_materials
from app.plugins.builtin import BUILTIN_PLUGINS_DIR
from app.plugins.materials import (
    MaterialDeclarationError,
    declaration_for,
    manifest_declarations_for,
)
from app.repositories.edition_pool import PoolRead
from app.repositories.editions import EditionReadRepo
from app.repositories.paper_sections import PaperSourceLink
from app.services.curated_facts import facts_with_memo
from thedailytea_sdk.manifest import PluginDeclarations


@dataclass(frozen=True)
class SectionMaterialCapture:
    forecast: RoutingForecast
    offers: tuple[SectionOffer, ...]
    facts: Mapping[str, ItemFacts]
    loaded: PoolRead
    plugin_ids: Mapping[uuid.UUID, str]


def material_roots(plugins_dir: Path | None) -> list[Path]:
    roots = [BUILTIN_PLUGINS_DIR]
    if plugins_dir is not None:
        roots.append(plugins_dir)
    return roots


def style_claims(style: Style, config: PaperSectionConfig) -> dict[str, tuple[FormPredicate, ...]]:
    claims: dict[str, tuple[FormPredicate, ...]] = {}
    for spec in config.sections:
        desk = style.desk_row(spec.id)
        if desk is not None and desk.claim:
            claims[spec.id] = desk.claim
    return claims


async def capture_section_materials(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    style: Style,
    links: Sequence[PaperSourceLink],
    config: PaperSectionConfig,
    now: datetime,
    plugins_dir: Path | None = None,
    loaded: PoolRead | None = None,
) -> SectionMaterialCapture:
    live = [link for link in links if not link.removed and not link.muted]
    by_source = {link.source_id: link for link in live}
    extra: list[Reason] = []
    if not live:
        forecast = route_materials(
            sections=config.sections,
            routes=config.routes,
            offers=(),
            style_claims=style_claims(style, config),
            graph=config.graph,
        ).model_copy(
            update={
                "reasons": (
                    Reason(
                        kind="desk",
                        code="routing.no_sources",
                        params={"sections": len(config.sections)},
                    ),
                )
            }
        )
        return SectionMaterialCapture(
            forecast=forecast,
            offers=(),
            facts={},
            loaded=PoolRead([], [], {}),
            plugin_ids={},
        )
    pool = loaded or await EditionReadRepo(session).load_pool(
        profile_id=paper_id,
        user_id=user_id,
        source_ids=[link.source_id for link in live],
        now=now,
    )
    roots = material_roots(plugins_dir)
    declarations: dict[str, dict[str, tuple[str, ...]]] = {}
    declared_plugins: dict[str, PluginDeclarations] = {}
    inaccessible: set[str] = set()
    offers: list[SectionOffer] = []
    facts_by_offer: dict[str, ItemFacts] = {}
    undeclared: set[tuple[str, str]] = set()
    plugin_ids: dict[uuid.UUID, str] = {}
    for candidate in pool.candidates:
        link = by_source.get(candidate.source_id)
        if link is None:
            continue
        plugin_id = link.plugin_id
        plugin_ids[link.source_id] = plugin_id
        if plugin_id not in declared_plugins:
            declared_plugins[plugin_id] = manifest_declarations_for(plugin_id, roots)
        plugin_declared = declared_plugins[plugin_id]
        if plugin_declared.facts_capabilities:
            stored = StoredVersion(
                item_id=str(candidate.ref.item_id),
                version_id=str(candidate.ref.item_version_id),
                source_id=str(candidate.source_id),
                plugin_id=plugin_id,
                type=candidate.item_type,
                payload=candidate.payload,
                title=candidate.title,
                url=candidate.url,
                published_at=candidate.ref.published_at,
                outlet=link.name,
                stated_name=link.stated_name,
                behaviours=plugin_declared.behaviours,
                facts_contract=plugin_declared.facts_contract,
                facts_capabilities=plugin_declared.facts_capabilities,
            )
            try:
                validate_payload_facts(
                    candidate.payload,
                    declared_capabilities=plugin_declared.facts_capabilities,
                    declared_contract=plugin_declared.facts_contract or FACTS_CONTRACT_VERSION,
                )
            except DeclaredFactsError as error:
                extra.append(
                    Reason(
                        kind="desk",
                        code="routing.material_invalid",
                        params={"plugin": plugin_id, "cause": error.code},
                    )
                )
                continue
            try:
                facts = facts_with_memo(stored, siblings=(), source_pictures={}, named_hosts={})
            except FactsError as error:
                extra.append(
                    Reason(
                        kind="desk",
                        code="routing.material_unreadable",
                        params={
                            "source": link.alias,
                            "item": str(candidate.ref.item_id),
                            "cause": type(error).__name__,
                        },
                    )
                )
                continue
            offer = offer_from_declared(
                stored,
                source_key=link.alias,
                priority=min(max(link.priority, 1), 5),
                picture_facts=facts.picture.facts if facts.picture is not None else None,
                item_version_id=str(candidate.ref.item_version_id),
            )
            offers.append(offer)
            facts_by_offer[offer.id] = facts
            continue
        if plugin_id not in declarations and plugin_id not in inaccessible:
            try:
                declarations[plugin_id] = declaration_for(plugin_id, roots)
            except MaterialDeclarationError as error:
                declarations[plugin_id] = {}
                inaccessible.add(plugin_id)
                extra.append(
                    Reason(
                        kind="desk",
                        code="routing.material_invalid",
                        params={"plugin": plugin_id, "cause": error.code},
                    )
                )
        caps = declarations.get(plugin_id, {}).get(candidate.item_type)
        if not caps:
            mark = (plugin_id, candidate.item_type)
            if mark not in undeclared:
                undeclared.add(mark)
                extra.append(
                    Reason(
                        kind="desk",
                        code="routing.material_undeclared",
                        params={"plugin": plugin_id, "kind": candidate.item_type},
                    )
                )
            continue
        stored = StoredVersion(
            item_id=str(candidate.ref.item_id),
            version_id=str(candidate.ref.item_version_id),
            source_id=str(candidate.source_id),
            plugin_id=plugin_id,
            type=candidate.item_type,
            payload=candidate.payload,
            title=candidate.title,
            url=candidate.url,
            published_at=candidate.ref.published_at,
            outlet=link.name,
            stated_name=link.stated_name,
            behaviours=plugin_declared.behaviours,
            facts_contract=plugin_declared.facts_contract,
            facts_capabilities=plugin_declared.facts_capabilities,
        )
        try:
            facts = facts_with_memo(stored, siblings=(), source_pictures={}, named_hosts={})
        except FactsError as error:
            extra.append(
                Reason(
                    kind="desk",
                    code="routing.material_unreadable",
                    params={
                        "source": link.alias,
                        "item": str(candidate.ref.item_id),
                        "cause": type(error).__name__,
                    },
                )
            )
            continue
        offer = offer_from_facts(
            facts,
            item_type=candidate.item_type,
            source_key=link.alias,
            capabilities=caps,
            priority=min(max(link.priority, 1), 5),
            published_at=candidate.ref.published_at,
            item_version_id=str(candidate.ref.item_version_id),
        )
        offers.append(offer)
        facts_by_offer[offer.id] = facts
    forecast = route_materials(
        sections=config.sections,
        routes=config.routes,
        offers=offers,
        style_claims=style_claims(style, config),
        facts=facts_by_offer,
        graph=config.graph,
    )
    forecast = forecast.model_copy(update={"reasons": tuple(extra)})
    return SectionMaterialCapture(
        forecast=forecast,
        offers=tuple(offers),
        facts=facts_by_offer,
        loaded=pool,
        plugin_ids=plugin_ids,
    )


__all__ = ["SectionMaterialCapture", "capture_section_materials", "material_roots", "style_claims"]
