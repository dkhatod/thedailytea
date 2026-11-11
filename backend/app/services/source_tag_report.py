"""The per-user tag dry run: what a default-tag change would do, before it runs.

The owner approved default origin and kind tags and a collision conversion
(ADR-0052). Either can change what a stored section selects, so the change runs
behind a report that names each affected section and counts the items. This
service reads; it never writes. Applying the plan is a separate, reviewed step.

Counts are computed with the composer's **own** matcher on the section's **own**
pool, so the report cannot disagree with what a compose would do.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.arrange import blocks_of
from app.composition.feed import matches
from app.repositories.editions import EditionReadRepo, PoolCandidate, Source
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import SourceRepository
from app.services.plugins import get_manifest
from app.services.source_tags import TagChange, plan_tag_changes
from app.services.sources import kind_tags


@dataclass(frozen=True, slots=True)
class SelectionImpact:
    """One selector, before and after the proposed tag edit."""

    section_key: str
    # None for a section-level selector; the block key otherwise.
    block_key: str | None
    gained: tuple[str, ...]
    lost: tuple[str, ...]
    items_before: int
    items_after: int


@dataclass(frozen=True, slots=True)
class ProfileReport:
    profile_id: uuid.UUID
    name: str
    impacts: tuple[SelectionImpact, ...]


@dataclass(frozen=True, slots=True)
class TagReport:
    changes: tuple[TagChange, ...]
    profiles: tuple[ProfileReport, ...] = field(default_factory=tuple)

    @property
    def any_change(self) -> bool:
        return any(change.changed for change in self.changes)


async def tag_dry_run(
    session: AsyncSession, *, user_id: uuid.UUID, now: datetime | None = None
) -> TagReport:
    """Plan every tag edit for one user and its effect on each selector."""
    clock = now or datetime.now(UTC)
    rows = await SourceRepository(session, user_id=user_id).tag_context()
    links_by_profile: dict[uuid.UUID, list[dict[str, object]]] = {}
    for row in rows:
        links_by_profile.setdefault(row["profile_id"], []).append(row)  # type: ignore[arg-type]

    declared = await _declared_kinds(session, rows)
    plain: list[tuple[uuid.UUID, str, tuple[str, ...]]] = sorted(
        {
            (
                uuid.UUID(str(row["source_id"])),
                str(row["alias"]),
                tuple(str(tag) for tag in row["tags"] or ()),  # type: ignore[union-attr]
            )
            for row in rows
        },
        key=lambda one: (one[1], str(one[0])),
    )
    changes = plan_tag_changes(plain, declared)
    by_source = {change.source_id: change for change in changes}

    profiles = await ProfileRepository(session, user_id=user_id).list_live()
    reports: list[ProfileReport] = []
    for profile in profiles:
        links = links_by_profile.get(profile.id, [])
        if not links:
            continue
        sources = [_source_of(link) for link in links]
        proposed = [_with_tags(source, by_source.get(source.source_id)) for source in sources]
        # The paywall gate already dropped what the paper could not print, which
        # is the supply this report asks about (docs/adr/0070).
        pool = (
            await EditionReadRepo(session).load_pool(
                profile_id=profile.id,
                user_id=user_id,
                source_ids=[source.source_id for source in sources],
                now=clock,
            )
        ).candidates
        impacts = _impacts(profile.layout, sources, proposed, pool)
        reports.append(ProfileReport(profile_id=profile.id, name=profile.name, impacts=impacts))

    return TagReport(changes=changes, profiles=tuple(reports))


async def _declared_kinds(
    session: AsyncSession, rows: list[dict[str, object]]
) -> dict[uuid.UUID, tuple[str, ...]]:
    """The kinds each plugin can emit, read once per plugin."""
    by_plugin: dict[str, tuple[str, ...]] = {}
    declared: dict[uuid.UUID, tuple[str, ...]] = {}
    for row in rows:
        plugin_id = str(row["plugin_id"])
        if plugin_id not in by_plugin:
            manifest = await get_manifest(session, plugin_id)
            produces = manifest.get("produces") if manifest is not None else None
            kinds = kind_tags(produces if isinstance(produces, list) else None)
            by_plugin[plugin_id] = tuple(kinds)
        declared[row["source_id"]] = by_plugin[plugin_id]  # type: ignore[index]
    return declared


def _source_of(link: dict[str, object]) -> Source:
    return Source(
        source_id=link["source_id"],  # type: ignore[arg-type]
        name=str(link["alias"]),
        alias=str(link["alias"]),
        priority=0,
        tags=tuple(link["tags"] or ()),  # type: ignore[arg-type]
    )


def _with_tags(source: Source, change: TagChange | None) -> Source:
    if change is None or not change.changed:
        return source
    return Source(
        source_id=source.source_id,
        name=source.name,
        alias=source.alias,
        priority=source.priority,
        tags=change.after,
    )


def _impacts(
    layout: dict[str, object],
    current: list[Source],
    proposed: list[Source],
    pool: list[PoolCandidate],
) -> tuple[SelectionImpact, ...]:
    """Compare each stored selector against both tag sets."""
    schema = layout.get("schema")
    schema_number = schema if isinstance(schema, int) else 1
    impacts: list[SelectionImpact] = []
    sections = layout.get("sections")
    for section in sections if isinstance(sections, list) else ():
        if not isinstance(section, dict):
            continue
        key = str(section.get("key", ""))
        impacts.extend(_compare(section, None, key, current, proposed, pool))
        for spec in blocks_of(section, schema_number):
            # A contents block holds pointers, not a selection. A block that
            # names no source inherits the section's, which is reported once.
            if spec.look == "contents" or _all_sources(spec.selection):
                continue
            impacts.extend(_compare(spec.selection, spec.key, key, current, proposed, pool))
    return tuple(impacts)


def _all_sources(selection: Mapping[str, object]) -> bool:
    return (
        not selection.get("aliases") and not selection.get("tags") and not selection.get("groups")
    )


def _compare(
    selection: Mapping[str, object],
    block_key: str | None,
    section_key: str,
    current: list[Source],
    proposed: list[Source],
    pool: list[PoolCandidate],
) -> list[SelectionImpact]:
    before = matches(pool, selection, current)
    after = matches(pool, selection, proposed)
    before_by = {cand.ref.item_version_id: cand for cand in before}
    after_by = {cand.ref.item_version_id: cand for cand in after}
    if before_by.keys() == after_by.keys():
        return []
    return [
        SelectionImpact(
            section_key=section_key,
            block_key=block_key,
            gained=tuple(
                sorted(
                    {
                        cand.ref.source_alias
                        for key, cand in after_by.items()
                        if key not in before_by
                    }
                )
            ),
            lost=tuple(
                sorted(
                    {
                        cand.ref.source_alias
                        for key, cand in before_by.items()
                        if key not in after_by
                    }
                )
            ),
            items_before=len(before_by),
            items_after=len(after_by),
        )
    ]


__all__ = ["ProfileReport", "SelectionImpact", "TagReport", "tag_dry_run"]
