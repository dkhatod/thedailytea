"""Owner-scoped publication of one stored section as an append-only edition."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.job_digest import valid_idempotency_key
from app.core.job_errors import IdempotencyKeyMismatchError, InvalidIdempotencyKeyError
from app.curated.contracts.composition_identity import build_section_identity
from app.curated.contracts.edition_replay import (
    RecipeSection,
    RecipeSectionInput,
)
from app.curated.contracts.pack import PackManifest
from app.curated.contracts.paper_sections import PaperSectionSpec
from app.curated.contracts.procedural_section import SectionContract, SectionInput
from app.curated.contracts.style import Style
from app.curated.flow.section_engine import compose_sections
from app.curated.style_packs import PACKS, pack_style, read_section_pack
from app.repositories.compose_scope import next_edition_number, read_profile
from app.repositories.edition_pool import PoolRead
from app.repositories.edition_writes import EditionWriteRepo
from app.repositories.editions import EditionReadRepo, Source
from app.repositories.errors import NotFoundError
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.profiles import Profile, ProfileRepository
from app.services.artifact_manifest import font_records
from app.services.compose_publication import begin_snapshot, release_read, with_artifacts
from app.services.composed import Composed
from app.services.composer_record import CURRENT_VERSION
from app.services.curated_facts import load_plugin_declarations
from app.services.curated_frozen import frozen_style
from app.services.curated_recipe import (
    engine_revision_for_publish,
    hex_digest,
    iso_utc,
    recipe_sources,
    renditions_from_rows,
    sha256_prefixed,
)
from app.services.edition_counts import frozen_sources
from app.services.edition_day import local_date as edition_local_date
from app.services.edition_day import paper_timezone
from app.services.edition_pictures import bind_edition_pictures, rendition_bindings
from app.services.edition_publish import write_edition
from app.services.paper_errors import (
    SectionMaterialUnavailableError,
    SectionUnavailableError,
)
from app.services.paper_sections import SectionState, load_state
from app.services.replay_materials import load_materials
from app.services.section_material_capture import capture_section_materials
from app.services.section_recipe import (
    build_section_input,
    build_section_recipe,
    recipe_material_from_offer,
    recipe_offer_from_candidate,
    section_composer_record,
    section_rows,
)

MAX_PUBLISH_ATTEMPTS = 3


@dataclass(frozen=True)
class SectionBase:
    profile: Profile
    state: SectionState
    spec: PaperSectionSpec
    manifest: PackManifest
    contract: SectionContract
    style: Style
    sources: tuple[Source, ...]
    loaded: PoolRead
    fingerprint: str


@dataclass(frozen=True)
class PreparedSection:
    base: SectionBase
    recipe_section: RecipeSection
    section_input: SectionInput
    number: int
    local_date: date
    frozen_layout: dict[str, object]
    frozen_sources_map: dict[str, dict[str, object]]
    edition_id: uuid.UUID


@dataclass(frozen=True)
class SectionPublishOutcome:
    status_code: int
    body: dict[str, object]


def _iso_value(value: object) -> object:
    if isinstance(value, (datetime, date)):
        return iso_utc(value)
    return value


def _fingerprint(
    *,
    profile: Profile,
    state: SectionState,
    sources: Sequence[Source],
    loaded: PoolRead,
    contract: SectionContract,
    style: Style,
) -> str:
    def candidate_row(candidate: Any) -> str:
        ref = candidate.ref
        return str(
            [
                str(ref.item_id),
                str(ref.item_version_id),
                str(candidate.source_id),
                candidate.item_type,
                hex_digest(candidate.content_hash),
                int(candidate.content_hash_version),
                candidate.title,
                candidate.url,
                iso_utc(ref.published_at),
            ]
        )

    source_rows = [
        str(
            [
                str(source.source_id),
                source.name,
                source.alias,
                source.priority,
                list(source.tags),
                source.plugin_id,
                source.desk,
                source.treatment,
                source.stated_name,
            ]
        )
        for source in sources
    ]
    document = {
        "schedule": {key: _iso_value(value) for key, value in profile.schedule.items()},
        "config": state.config.model_dump(mode="json"),
        "sources": source_rows,
        "pool": sorted(candidate_row(candidate) for candidate in loaded.candidates),
        "refused": sorted(candidate_row(candidate) for candidate in loaded.refused),
        "contract": sha256_prefixed(contract.model_dump(mode="json")),
        "style": style.model_dump(mode="json", exclude={"presentation"}),
    }
    return sha256_prefixed(document)


async def _read_base(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    section_id: str,
    now: datetime,
) -> SectionBase:
    profile = await ProfileRepository(session, user_id=user_id).get(paper_id)
    state = await load_state(session, user_id=user_id, paper_id=paper_id)
    spec = next((one for one in state.config.sections if one.id == section_id), None)
    if spec is None:
        raise NotFoundError("section")
    pack_dir = PACKS / spec.id
    try:
        manifest, contract, _preview = read_section_pack(pack_dir)
        style = pack_style(pack_dir)
    except Exception as error:
        raise SectionUnavailableError(f"section {section_id!r} is unavailable") from error
    sources = tuple(
        await EditionReadRepo(session).load_sources(profile_id=paper_id, user_id=user_id)
    )
    live = [link for link in state.links if not link.removed and not link.muted]
    loaded = await EditionReadRepo(session).load_pool(
        profile_id=paper_id,
        user_id=user_id,
        source_ids=[link.source_id for link in live],
        now=now,
    )
    fingerprint = _fingerprint(
        profile=profile,
        state=state,
        sources=sources,
        loaded=loaded,
        contract=contract,
        style=style,
    )
    return SectionBase(
        profile=profile,
        state=state,
        spec=spec,
        manifest=manifest,
        contract=contract,
        style=style,
        sources=sources,
        loaded=loaded,
        fingerprint=fingerprint,
    )


async def _prepare(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    section_id: str,
    now: datetime,
    plugins_dir: Path | None,
    base: SectionBase,
) -> PreparedSection:
    captured = await capture_section_materials(
        session,
        user_id=user_id,
        paper_id=paper_id,
        style=base.state.style,
        links=base.state.links,
        config=base.state.config,
        now=now,
        plugins_dir=plugins_dir,
        loaded=base.loaded,
    )
    forecast = next((one for one in captured.forecast.sections if one.section == section_id), None)
    placements = forecast.items if forecast is not None else ()
    offers = {offer.id: offer for offer in captured.offers}
    candidates = {
        str(candidate.ref.item_version_id): candidate
        for candidate in (*base.loaded.candidates, *base.loaded.refused)
    }
    selected = []
    for placement in placements:
        offer = offers.get(placement.offer)
        if offer is None or offer.item_version_id is None:
            continue
        candidate = candidates.get(offer.item_version_id)
        if candidate is None:
            continue
        selected.append((offer, candidate))
    if not selected:
        raise SectionMaterialUnavailableError("section material is unavailable")
    local_day = edition_local_date(now=now, schedule=base.profile.schedule, trigger="manual")
    offers_recipe = tuple(
        recipe_offer_from_candidate(offer, candidate) for offer, candidate in selected
    )
    recipe_section = RecipeSection(
        input=RecipeSectionInput(
            id=base.spec.id,
            name=base.spec.name,
            date=local_day.isoformat(),
            intent=base.spec.intent,
            mode=base.spec.mode,
            seed=0,
            constraints=base.spec.constraints,
            graph=base.state.config.graph
            if base.state.config.graph.groups or base.state.config.graph.relations
            else None,
        ),
        sources=recipe_sources(base.sources),
        offers=offers_recipe,
    )
    stored_rows = await load_materials(
        session,
        user_id=user_id,
        materials=[recipe_material_from_offer(offer) for offer in offers_recipe],
    )
    declarations = await load_plugin_declarations(session)
    section_input, issues = build_section_input(
        recipe_section, stored_rows, declarations=declarations
    )
    if section_input is None or issues:
        raise SectionMaterialUnavailableError("section material is unavailable")
    number = await next_edition_number(session, profile_id=paper_id, user_id=user_id)
    frozen_sources_map = frozen_sources(
        base.sources, base.loaded.candidates, base.loaded.refused_counts, now
    )
    return PreparedSection(
        base=base,
        recipe_section=recipe_section,
        section_input=section_input,
        number=number,
        local_date=local_day,
        frozen_layout=frozen_style(base.style),
        frozen_sources_map=frozen_sources_map,
        edition_id=uuid.uuid4(),
    )


async def _compose(prepared: PreparedSection, *, user_id: uuid.UUID, now: datetime) -> Composed:
    base = prepared.base
    try:
        results = compose_sections(
            base.style,
            base.contract,
            prepared.section_input,
            frames=tuple(frame.frame_id for frame in base.style.frames),
            page_id=base.style.name,
            edition_id=str(prepared.edition_id),
        )
        refused = [
            frame for frame, result in results.items() if result.refused or result.plan is None
        ]
        if refused:
            raise SectionUnavailableError(f"section composition refused frame {refused[0]!r}")
        page_plans = {
            frame: cast("dict[str, object]", result.plan.model_dump(mode="json"))
            for frame, result in results.items()
            if result.plan is not None
        }
        item_rows, inclusions = section_rows(
            prepared.recipe_section,
            prepared.section_input,
            results,
            edition_id=prepared.edition_id,
            user_id=user_id,
        )
        lead = next(iter(results.values()))
        page_count = max(1, len(lead.plan.pages)) if lead.plan is not None else 1
        composed = Composed(
            edition_id=prepared.edition_id,
            profile_id=base.profile.id,
            user_id=user_id,
            number=prepared.number,
            local_date=prepared.local_date,
            composed_at=now,
            trigger="manual",
            frozen_layout=prepared.frozen_layout,
            frozen_sources=prepared.frozen_sources_map,
            composer_version=CURRENT_VERSION,
            item_rows=item_rows,
            cut_rows=[],
            window_cuts=0,
            seen_cuts=0,
            page_count=page_count,
            ceiling_cuts=0,
            geometry={},
            type_spec={},
            composer_plan=None,
            font_records=font_records(base.style),
            page_plans=page_plans,
            evaluation_key="",
            wire_rows=(),
            artifact_manifest=None,
            picture_rows=(),
            scheduled_slot=None,
            inclusions=tuple(inclusions),
            retention=None,
            replay_recipe=None,
        )
        composed = await bind_edition_pictures(composed)
        composed = with_artifacts(composed)
        bindings = rendition_bindings(composed.page_plans or {}, composed.picture_rows)
        identity = build_section_identity(
            base.style,
            base.contract,
            prepared.section_input,
            base_style=base.manifest.base_style,
            engine_revision=engine_revision_for_publish(),
            renditions=renditions_from_rows(composed.picture_rows),
        )
        recipe = build_section_recipe(
            section=prepared.recipe_section,
            identity=identity,
            edition_id=prepared.edition_id,
            paper_id=base.profile.id,
            number=prepared.number,
            local_date=prepared.local_date,
            composed_at=now,
            trigger="manual",
            scheduled_slot=None,
            pinned_timezone=paper_timezone(base.profile.schedule),
            frozen_layout=prepared.frozen_layout,
            frozen_sources=prepared.frozen_sources_map,
            rendition_bindings=bindings,
        )
        record = section_composer_record(
            style=base.style, input_=prepared.section_input, identity=identity
        )
        return replace(
            composed,
            composer_plan={"section": record.model_dump(mode="json")},
            replay_recipe=recipe.model_dump(mode="json"),
        )
    except SectionUnavailableError:
        raise
    except Exception as error:
        raise SectionUnavailableError("section cannot be composed") from error


def _stale_conflict(error: IntegrityError) -> bool:
    orig = getattr(error, "orig", None)
    if getattr(orig, "sqlstate", None) != "23505":
        return False
    diag = getattr(orig, "diag", None)
    name = getattr(diag, "constraint_name", None) or getattr(orig, "constraint_name", None)
    return name in {"editions_paper_id_number_key", "publication_requests_pkey"}


async def _publish_row(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> dict[str, object]:
    row = (
        (
            await session.execute(
                text(
                    "SELECT id, paper_id, number, local_date, composed_at, trigger, replay_recipe"
                    " FROM editions WHERE id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": user_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise NotFoundError("edition")
    recipe = row["replay_recipe"]
    section_id = None
    if isinstance(recipe, Mapping):
        section = recipe.get("section")
        if isinstance(section, Mapping):
            recipe_input = section.get("input")
            if isinstance(recipe_input, Mapping):
                section_id = recipe_input.get("id")
    return {
        "edition_id": str(row["id"]),
        "paper_id": str(row["paper_id"]),
        "section_id": section_id,
        "number": int(row["number"]),
        "local_date": row["local_date"].isoformat()
        if isinstance(row["local_date"], date)
        else str(row["local_date"]),
        "composed_at": iso_utc(row["composed_at"])
        if isinstance(row["composed_at"], datetime)
        else str(row["composed_at"]),
        "trigger": str(row["trigger"]),
    }


async def publish_section(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    section_id: str,
    now: datetime,
    idempotency_key: str | None = None,
    plugins_dir: Path | None = None,
) -> SectionPublishOutcome:
    if idempotency_key is not None and not valid_idempotency_key(idempotency_key):
        raise InvalidIdempotencyKeyError()
    request_key = f"section:{idempotency_key}" if idempotency_key is not None else None
    for attempt in range(1, MAX_PUBLISH_ATTEMPTS + 1):
        await begin_snapshot(session)
        if request_key is not None:
            prior = await EditionWriteRepo(session).find_publication(
                user_id=user_id, profile_id=paper_id, request_key=request_key
            )
            if prior is not None:
                body = await _publish_row(session, user_id=user_id, edition_id=prior)
                await release_read(session)
                if body["section_id"] != section_id:
                    raise IdempotencyKeyMismatchError()
                return SectionPublishOutcome(status_code=200, body=body)
        base = await _read_base(
            session, user_id=user_id, paper_id=paper_id, section_id=section_id, now=now
        )
        prepared = await _prepare(
            session,
            user_id=user_id,
            paper_id=paper_id,
            section_id=section_id,
            now=now,
            plugins_dir=plugins_dir,
            base=base,
        )
        await release_read(session)
        composed = await _compose(prepared, user_id=user_id, now=now)
        await read_profile(session, profile_id=paper_id, user_id=user_id, lock=True)
        if request_key is not None:
            prior = await EditionWriteRepo(session).find_publication(
                user_id=user_id, profile_id=paper_id, request_key=request_key
            )
            if prior is not None:
                body = await _publish_row(session, user_id=user_id, edition_id=prior)
                await session.rollback()
                if body["section_id"] != section_id:
                    raise IdempotencyKeyMismatchError()
                return SectionPublishOutcome(status_code=200, body=body)
        number = await next_edition_number(session, profile_id=paper_id, user_id=user_id)
        current = await _read_base(
            session, user_id=user_id, paper_id=paper_id, section_id=section_id, now=now
        )
        if number != composed.number or current.fingerprint != base.fingerprint:
            await session.rollback()
            if attempt == MAX_PUBLISH_ATTEMPTS:
                break
            continue
        writes = EditionWriteRepo(session)
        try:
            edition_id = await write_edition(
                writes,
                composed,
                page_plans=EditionPagePlanRepo(session, user_id=user_id),
            )
            if request_key is not None:
                await writes.record_publication(
                    user_id=user_id,
                    profile_id=paper_id,
                    request_key=request_key,
                    edition_id=edition_id,
                )
        except IntegrityError as error:
            if not _stale_conflict(error):
                raise
            await session.rollback()
            continue
        body = await _publish_row(session, user_id=user_id, edition_id=edition_id)
        return SectionPublishOutcome(status_code=201, body=body)
    raise SectionUnavailableError("section could not be published from a stable snapshot")


__all__ = ["SectionPublishOutcome", "publish_section"]
