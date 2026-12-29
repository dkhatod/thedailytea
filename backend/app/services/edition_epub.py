"""Read-only EPUB 3 accessible twin for one frozen edition.

The loader opens the owned edition through the frozen manifest gate, reads its stored
EditorialPlan and pinned item versions, rebuilds the facts those versions state, and hands
them to the pure twin renderer. Nothing is composed, downloaded or written.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import cast

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.facts import FactsError, StoredVersion, build_facts
from app.curated.facts.dividers import source_picture_posts
from app.curated.facts.source_names import names_by_host
from app.plugins.manifest import PluginDeclarations, declarations_from_stored
from app.repositories.plugins import declarations_for_plugins
from app.services.accessible_twin import TwinExportError, TwinProvenance
from app.services.accessible_twin_epub import linear_edition_epub
from app.services.artifact_verify import verify_inclusions
from app.services.edition_artifacts import EditionArtifactUnavailable, open_edition

_EDITION = text(
    "SELECT id, number, local_date, composed_at, composition_plan, source_snapshot"
    " FROM editions WHERE id = :e AND user_id = :u"
)
_ITEMS = text(
    "SELECT ei.rundown_group, ei.position, ei.reasons, ei.item_version_id,"
    " v.item_id, v.type, v.title, v.url, v.published_at, v.payload,"
    " i.source_id, s.plugin_id, s.name AS source_label,"
    " s.stated_name AS source_stated_name"
    " FROM edition_items ei"
    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
    " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
    " JOIN sources s ON s.id = i.source_id AND s.user_id = i.user_id"
    " WHERE ei.edition_id = :e AND ei.user_id = :u"
    " ORDER BY ei.rundown_group, ei.position"
)


@dataclass(frozen=True)
class EditionEpub:
    filename: str
    body: bytes


def _safe_date(value: object) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", str(value)).strip("._-")
    return cleaned[:48] or "edition"


def _mapping(value: object) -> Mapping[str, object]:
    return cast("Mapping[str, object]", value) if isinstance(value, Mapping) else {}


def _source_lookup(snapshot: Mapping[str, object]) -> dict[str, Mapping[str, object]]:
    found: dict[str, Mapping[str, object]] = {}
    for entry in snapshot.values():
        if isinstance(entry, Mapping):
            source_id = entry.get("source_id")
            if isinstance(source_id, str) and source_id:
                found[source_id] = cast("Mapping[str, object]", entry)
    return found


def _provenance(
    manifest: Mapping[str, object], composition_plan: Mapping[str, object]
) -> TwinProvenance:
    edition = _mapping(manifest.get("edition"))
    contracts = _mapping(manifest.get("contracts"))
    snapshots = _mapping(manifest.get("snapshots"))
    retention = _mapping(manifest.get("retention"))
    number = edition.get("number")
    schema = contracts.get("plan_schema_version")
    if not isinstance(number, int) or isinstance(number, bool):
        raise EditionArtifactUnavailable()
    if not isinstance(schema, int) or isinstance(schema, bool):
        raise EditionArtifactUnavailable()
    left_out = composition_plan.get("left_out")
    omitted = len(left_out) if isinstance(left_out, list) else 0
    required = (
        edition.get("local_date"),
        edition.get("composed_at"),
        manifest.get("manifest_digest"),
        contracts.get("composition_version"),
        retention.get("mode"),
        snapshots.get("frozen_layout_sha256"),
        snapshots.get("frozen_sources_sha256"),
    )
    if not all(isinstance(one, str) for one in required):
        raise EditionArtifactUnavailable()
    local_date, composed_at, digest, version, mode, layout, sources = cast(
        "tuple[str, str, str, str, str, str, str]", required
    )
    return TwinProvenance(
        edition_number=number,
        local_date=local_date,
        composed_at=composed_at,
        manifest_digest=digest,
        composition_version=version,
        plan_schema_version=schema,
        retention_mode=mode,
        frozen_layout_sha256=layout,
        frozen_sources_sha256=sources,
        omitted_count=omitted,
    )


def _stored_version(
    row: Mapping[str, object],
    frozen_sources: Mapping[str, Mapping[str, object]],
    declarations: Mapping[str, PluginDeclarations] | None = None,
) -> StoredVersion:
    source_id = str(row["source_id"])
    source = frozen_sources.get(source_id, {})
    outlet = source.get("name", row.get("source_label"))
    stated = source.get("stated_name", row.get("source_stated_name"))
    frozen_plugin = source.get("plugin_id")
    plugin = (
        frozen_plugin if isinstance(frozen_plugin, str) and frozen_plugin else row.get("plugin_id")
    )
    payload = row.get("payload")
    published = row.get("published_at")
    title = row.get("title")
    url = row.get("url")
    plugin_id = str(plugin or "")
    declared = (declarations or {}).get(plugin_id, PluginDeclarations())
    return StoredVersion(
        item_id=str(row["item_id"]),
        version_id=str(row["item_version_id"]),
        source_id=source_id,
        plugin_id=plugin_id,
        type=str(row["type"]),
        payload=cast("Mapping[str, object]", payload) if isinstance(payload, Mapping) else {},
        title=title if isinstance(title, str) else None,
        url=url if isinstance(url, str) else None,
        published_at=published if isinstance(published, datetime) else None,
        outlet=outlet if isinstance(outlet, str) and outlet else None,
        stated_name=stated if isinstance(stated, str) and stated else None,
        behaviours=declared.behaviours,
        facts_contract=declared.facts_contract,
        facts_capabilities=declared.facts_capabilities,
    )


async def export_edition_epub(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
) -> EditionEpub | None:
    """Export one owned frozen edition as an accessible EPUB 3 container, or None."""
    opened = await open_edition(session, user_id=user_id, edition_id=edition_id)
    if opened is None:
        return None
    params = {"e": edition_id, "u": user_id}
    edition_row = (await session.execute(_EDITION, params)).mappings().one_or_none()
    if edition_row is None:
        return None
    composition_plan = _mapping(edition_row["composition_plan"])
    try:
        plan = EditorialPlan.model_validate(composition_plan.get("editorial"))
    except ValidationError as error:
        raise EditionArtifactUnavailable() from error
    if plan.edition_id != str(edition_id) or plan.date != edition_row["local_date"]:
        raise EditionArtifactUnavailable()
    contracts = _mapping(opened.manifest.get("contracts"))
    if str(plan.schema_version) != str(contracts.get("plan_schema_version")):
        raise EditionArtifactUnavailable()
    item_rows: list[dict[str, object]] = [
        {str(key): value for key, value in row.items()}
        for row in (await session.execute(_ITEMS, params)).mappings().all()
    ]
    if verify_inclusions(opened.manifest, item_rows):
        raise EditionArtifactUnavailable()
    frozen_sources = _mapping(edition_row["source_snapshot"])
    source_names = tuple(
        str(entry["name"])
        for entry in frozen_sources.values()
        if isinstance(entry, Mapping)
        and isinstance(entry.get("name"), str)
        and str(entry["name"]).strip()
    )
    siblings = source_names or tuple(
        sorted(
            {
                str(row["source_label"])
                for row in item_rows
                if isinstance(row.get("source_label"), str) and row["source_label"]
            }
        )
    )
    lookup = _source_lookup(frozen_sources)
    plugin_ids = {
        str(plugin)
        for row in item_rows
        for plugin in (
            row.get("plugin_id") or lookup.get(str(row.get("source_id")), {}).get("plugin_id"),
        )
        if plugin
    }
    stored_declarations = await declarations_for_plugins(session, plugin_ids=sorted(plugin_ids))
    declarations = {
        plugin_id: declarations_from_stored(raw) for plugin_id, raw in stored_declarations.items()
    }
    versions = [_stored_version(row, lookup, declarations) for row in item_rows]
    source_pictures = source_picture_posts(versions)
    named_hosts = names_by_host(versions)
    facts: dict[str, ItemFacts] = {}
    for version in versions:
        try:
            facts[version.item_id] = build_facts(
                version,
                siblings=siblings,
                source_pictures=source_pictures,
                named_hosts=named_hosts,
            )
        except (FactsError, ValueError) as error:
            raise EditionArtifactUnavailable() from error
    provenance = _provenance(opened.manifest, composition_plan)
    try:
        body = linear_edition_epub(plan, facts, provenance=provenance)
    except TwinExportError as error:
        raise EditionArtifactUnavailable() from error
    filename = (
        f"the-daily-tea-{_safe_date(provenance.local_date)}-no-{provenance.edition_number}.epub"
    )
    return EditionEpub(filename=filename, body=body)
