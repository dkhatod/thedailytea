"""The curated inputs read once, then decided outside the database transaction.

A capture owns the exact paper, source configuration, pool versions, history and
desks a compose used. The final publication rechecks that fingerprint under the paper
lock before it writes, so work computed from stale inputs is discarded.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from app.compose_families import OnStage, compose_workers
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style
from app.curated.facts import FactsError
from app.curated.facts.dividers import source_picture_posts
from app.curated.facts.source_names import names_by_host
from app.curated.flow.furniture.end import goodbye_words
from app.curated.flow.stage_timer import StageTotals, timed
from app.curated.runtime import fanout as fanout_mod
from app.curated.styles import load_style
from app.repositories.compose_scope import source_configs
from app.repositories.curated_history import CuratedMemory
from app.repositories.editions import PoolCandidate, PoolRead, Profile, Source
from app.repositories.plugins import credits_for_sources
from app.repositories.profile_desks import DeskChoice
from app.services.artifact_manifest import font_records
from app.services.curated_facts import (
    _left_out,
    _stored,
    facts_with_memo,
    load_plugin_declarations,
)
from app.services.curated_frozen import frozen_style
from app.services.edition_header import edition_header
from app.services.paper_desks import topic_from_feed
from app.services.picture_facts_resolve import with_stored_facts
from app.services.source_cap import cap_source_pool
from app.services.source_sections import (
    style_for_followed_sources,
    words_for_desks,
)
from thedailytea_sdk.manifest import PluginDeclarations

if TYPE_CHECKING:
    from app.services.curated_compose import CuratedComposeService, CuratedRun

HISTORY_DAYS = 7


@dataclass(frozen=True)
class RawInputs:
    profile: Profile
    sources: tuple[Source, ...]
    loaded: PoolRead
    history: CuratedMemory
    desks: tuple[DeskChoice, ...]
    plugin_ids: Mapping[uuid.UUID, str]
    configs: Mapping[uuid.UUID, Mapping[str, object]]
    credits: Mapping[uuid.UUID, Mapping[str, object]]
    declarations: Mapping[str, PluginDeclarations]


@dataclass(frozen=True)
class CuratedInputs:
    profile: Profile
    sources: tuple[Source, ...]
    loaded: PoolRead
    history: CuratedMemory
    desks: tuple[DeskChoice, ...]
    plugin_ids: Mapping[uuid.UUID, str]
    configs: Mapping[uuid.UUID, Mapping[str, object]]
    declarations: Mapping[str, PluginDeclarations]
    number: int
    local_date: date
    frozen_sources: dict[str, dict[str, object]]
    fingerprint: str


def _iso(value: object) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _source_row(source: Source, plugin_ids: Mapping[uuid.UUID, str], configs: Mapping) -> dict:
    return {
        "source_id": str(source.source_id),
        "name": source.name,
        "alias": source.alias,
        "priority": source.priority,
        "tags": list(source.tags),
        "desk": source.desk,
        "treatment": source.treatment,
        "stated_name": source.stated_name,
        "next_fetch_at": _iso(source.next_fetch_at),
        "plugin_id": plugin_ids.get(source.source_id),
        "config": configs.get(source.source_id, {}),
    }


def _pool_row(candidate: Any) -> tuple:
    ref = candidate.ref
    return (
        str(ref.item_id),
        str(ref.item_version_id),
        str(candidate.source_id),
        candidate.title,
        candidate.url,
        candidate.item_type,
        _iso(ref.published_at),
        _iso(ref.first_seen_at),
        ref.canonical_url,
        ref.kind,
    )


def _raw_document(raw: RawInputs, *, number: int, day: date, frozen: Mapping) -> dict:
    return {
        "profile": {"name": raw.profile.name, "schedule": raw.profile.schedule},
        "sources": [_source_row(source, raw.plugin_ids, raw.configs) for source in raw.sources],
        "desks": [
            {
                "desk_id": choice.desk_id,
                "room": choice.room,
                "hidden": choice.hidden,
                "position": choice.position,
            }
            for choice in raw.desks
        ],
        "history": {
            "featured": {
                key: value.isoformat() if isinstance(value, date) else str(value)
                for key, value in sorted(raw.history.featured.items())
            },
            "opened": sorted(raw.history.opened),
        },
        "pool": sorted(_pool_row(candidate) for candidate in raw.loaded.candidates),
        "refused": sorted(_pool_row(candidate) for candidate in raw.loaded.refused),
        "refused_counts": raw.loaded.refused_counts,
        "number": number,
        "local_date": day.isoformat(),
        "frozen_sources": frozen,
    }


def input_fingerprint(
    raw: RawInputs,
    *,
    number: int,
    day: date,
    frozen: Mapping,
    now: datetime,
    trigger: str,
    slot: datetime | None,
    pinned_timezone: str | None,
) -> str:
    document = {
        **_raw_document(raw, number=number, day=day, frozen=frozen),
        "now": now.isoformat(),
        "trigger": trigger,
        "slot": _iso(slot),
        "pinned_timezone": pinned_timezone,
    }
    encoded = json.dumps(document, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode()).hexdigest()


async def read_raw(service: CuratedComposeService, *, profile: Profile, now: datetime) -> RawInputs:
    reads = service._reads
    sources = tuple(await reads.load_sources(profile_id=profile.id, user_id=profile.user_id))
    loaded = await reads.load_pool(
        profile_id=profile.id,
        user_id=profile.user_id,
        source_ids=[source.source_id for source in sources],
        now=now,
    )
    history = await service._history.read(
        profile_id=profile.id, since=now - timedelta(days=HISTORY_DAYS)
    )
    desks = tuple(await service._desks.list(profile.id))
    source_ids = [source.source_id for source in sources]
    plugin_ids = dict(await service._plugins.plugins(source_ids))
    declarations = await load_plugin_declarations(service._session)
    configs = await source_configs(service._session, user_id=profile.user_id, source_ids=source_ids)
    by_plugin = await credits_for_sources(service._session, plugin_ids=plugin_ids)
    credits = {
        source_id: by_plugin[plugin_id]
        for source_id, plugin_id in plugin_ids.items()
        if plugin_id in by_plugin
    }
    return RawInputs(
        profile=profile,
        sources=sources,
        loaded=loaded,
        history=history,
        desks=desks,
        plugin_ids=plugin_ids,
        configs=configs,
        credits=credits,
        declarations=declarations,
    )


async def capture_inputs(
    service: CuratedComposeService,
    *,
    profile: Profile,
    now: datetime,
    trigger: str,
    slot: datetime | None,
    pinned_timezone: str | None,
) -> CuratedInputs:
    raw = await read_raw(service, profile=profile, now=now)
    number, day, frozen = await edition_header(
        service._reads,
        profile=profile,
        sources=raw.sources,
        pool=raw.loaded.candidates,
        refused=raw.loaded.refused_counts,
        now=now,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
        credits=raw.credits,
    )
    fingerprint = input_fingerprint(
        raw,
        number=number,
        day=day,
        frozen=frozen,
        now=now,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
    )
    return CuratedInputs(
        profile=profile,
        sources=raw.sources,
        loaded=raw.loaded,
        history=raw.history,
        desks=raw.desks,
        plugin_ids=raw.plugin_ids,
        configs=raw.configs,
        declarations=raw.declarations,
        number=number,
        local_date=day,
        frozen_sources=frozen,
        fingerprint=fingerprint,
    )


async def decision_fingerprint(
    service: CuratedComposeService,
    *,
    profile: Profile,
    now: datetime,
    trigger: str,
    slot: datetime | None,
    pinned_timezone: str | None,
) -> tuple[int, str]:
    raw = await read_raw(service, profile=profile, now=now)
    number, day, frozen = await edition_header(
        service._reads,
        profile=profile,
        sources=raw.sources,
        pool=raw.loaded.candidates,
        refused=raw.loaded.refused_counts,
        now=now,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
        credits=raw.credits,
    )
    return number, input_fingerprint(
        raw,
        number=number,
        day=day,
        frozen=frozen,
        now=now,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
    )


def topic_words(inputs: CuratedInputs, style: Style | None = None) -> tuple[str, ...]:
    """The followed topic words a paper's sources state, in source order."""
    base = style or load_style("magazine")
    words = [
        word
        for source in inputs.sources
        if inputs.plugin_ids.get(source.source_id) == "google_news"
        for word in [topic_from_feed(inputs.configs.get(source.source_id, {}).get("feed"))]
        if word is not None
    ]
    words.extend(
        word
        for word in words_for_desks(base, [source.desk for source in inputs.sources])
        if word not in words
    )
    return tuple(dict.fromkeys(words))


async def build_facts(
    service: CuratedComposeService,
    candidates: Sequence[PoolCandidate],
    sources: Sequence[Source],
    *,
    plugin_ids: Mapping[uuid.UUID, str] | None = None,
    declarations: Mapping[str, PluginDeclarations] | None = None,
    frozen_picture_facts: Mapping[str, str] | None = None,
) -> tuple[dict[str, ItemFacts], list[dict[str, object]]]:
    outlets = {source.source_id: source.name for source in sources}
    stated_names = {source.source_id: source.stated_name for source in sources}
    plugins = (
        dict(plugin_ids)
        if plugin_ids is not None
        else await service._plugins.plugins([source.source_id for source in sources])
    )
    declared_plugins = declarations or {}
    built: dict[str, ItemFacts] = {}
    left_out: list[dict[str, object]] = []
    versions = [
        _stored(
            candidate,
            outlet=outlets.get(candidate.source_id),
            plugin_id=plugins[candidate.source_id],
            stated_name=stated_names.get(candidate.source_id),
            declarations=declared_plugins.get(plugins[candidate.source_id], PluginDeclarations()),
        )
        for candidate in candidates
    ]
    versions = [
        replace(
            stored,
            payload=with_stored_facts(stored.payload, frozen=frozen_picture_facts),
        )
        for stored in versions
    ]
    source_pictures = source_picture_posts(versions)
    named = names_by_host(versions)
    siblings = tuple(name for name in outlets.values() if name)
    for candidate, stored in zip(candidates, versions, strict=True):
        try:
            facts = facts_with_memo(
                stored,
                siblings=siblings,
                source_pictures=source_pictures,
                named_hosts=named,
            )
        except FactsError as error:
            left_out.append(_left_out(candidate, "facts", error_type=type(error).__name__))
            continue
        built[facts.item_id] = facts
    return built, left_out


async def compose_run(
    service: CuratedComposeService,
    inputs: CuratedInputs,
    *,
    now: datetime,
    fullest_desk: str | None = None,
    followed: Style | None = None,
    on_stage: OnStage | None = None,
) -> CuratedRun:
    from app.services import curated_compose

    with StageTotals(on_stage) as stages:
        sink = stages.sink
        with timed(sink, "compose.setup"):
            sources = list(inputs.sources)
            candidates, capped = cap_source_pool(list(inputs.loaded.candidates), sources)
        with timed(sink, "compose.facts"):
            facts, left_out = await service.facts(
                candidates,
                sources,
                plugin_ids=inputs.plugin_ids,
                declarations=inputs.declarations,
            )
        left_out.extend(capped)
        with timed(sink, "compose.setup"):
            base_style = load_style(service._style_name)
            words = topic_words(inputs, base_style)
            style = followed or style_for_followed_sources(
                base_style, words, [source.desk for source in sources]
            )
            edition_id = uuid.uuid4()
            source_by_item = {
                str(candidate.ref.item_id): str(candidate.source_id)
                for candidate in inputs.loaded.candidates
            }
            capped_counts: dict[str, int] = {}
            for entry in capped:
                source_id = source_by_item[str(entry["item_id"])]
                capped_counts[source_id] = capped_counts.get(source_id, 0) + 1
            executor = fanout_mod.executor(compose_workers())
        with timed(sink, "compose.editorial"):
            variants = await service.editorial_set(
                profile=inputs.profile,
                now=now,
                day=inputs.local_date,
                edition_id=edition_id,
                facts=facts,
                sources=sources,
                capped=capped_counts,
                words_per_minute=style.words_per_minute,
                cut_rule=style.body_cut,
                style=style,
                fullest_desk=fullest_desk,
                executor=executor,
                memory=inputs.history,
                choices=inputs.desks,
            )
        with timed(sink, "compose.setup"):
            frozen_layout = frozen_style(style)
            font_records_now = font_records(style)
            goodbye = goodbye_words(getattr(inputs.profile, "schedule", None), now)
        plans = curated_compose.compose_plans(
            style=style,
            editorial=variants.variants[0].plan,
            facts=facts,
            goodbye=goodbye,
            variants=variants.variants,
            on_stage=sink,
            executor=executor,
        )
        with timed(sink, "compose.setup"):
            from app.services.curated_recipe import editorial_basis

            basis = editorial_basis(
                style=style,
                profile=inputs.profile,
                sources=sources,
                desks=inputs.desks,
                history=inputs.history,
                topic_words=words,
                pool=inputs.loaded.candidates,
                refused=inputs.loaded.refused,
                configs=inputs.configs,
                facts=facts,
            )
            return curated_compose.CuratedRun(
                edition_id=edition_id,
                number=inputs.number,
                local_date=inputs.local_date,
                frozen_sources=inputs.frozen_sources,
                frozen_layout=frozen_layout,
                font_records=font_records_now,
                plans=plans,
                left_out=tuple(left_out),
                replay_basis=basis,
            )
