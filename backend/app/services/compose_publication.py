"""Publication orchestration: capture, compute outside the transaction, recheck, insert.

The paper row is locked only for the short final transaction. Work computed from a
stale snapshot is discarded and retried within a bounded budget; a lost worker lease
or a stale input never writes a partial edition.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.style import Style
from app.repositories.compose_scope import (
    next_edition_number,
    owner_for,
    read_profile,
)
from app.repositories.edition_writes import EditionWriteRepo
from app.repositories.ingest_attempts import IngestAttemptRepository
from app.repositories.page_plans import EditionPagePlanRepo
from app.services.artifact_manifest import (
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    build_artifact_manifest,
)
from app.services.compose import ComposeService
from app.services.compose_key import evaluation_key
from app.services.composed import Composed
from app.services.curated_compose import (
    CuratedComposeService,
    CuratedRun,
    composer_plan,
    item_rows,
    stored_plans,
)
from app.services.curated_inputs import (
    capture_inputs,
    compose_run,
    decision_fingerprint,
)
from app.services.curated_recipe import (
    build_editorial_recipe,
    edition_trigger,
    engine_revision_for_publish,
)
from app.services.edition_pictures import (
    bind_edition_pictures,
    manifest_assets,
    rendition_bindings,
)
from app.services.edition_publish import write_edition
from app.services.manifest_inclusions import inclusion_rows
from app.services.reader_plan import wire_artifacts

MAX_PUBLISH_ATTEMPTS = 3


class PublicationStale(RuntimeError):
    code = "stale_publish"

    def __init__(self, attempts: int) -> None:
        self.attempts = attempts
        super().__init__("publication inputs changed during compose")

    @property
    def reason(self) -> dict[str, object]:
        return {
            "kind": "publication",
            "code": "stale_inputs",
            "params": {"attempts": self.attempts},
        }


class PublicationLeaseLost(RuntimeError):
    code = "stale_publish"

    @property
    def reason(self) -> dict[str, object]:
        return {"kind": "publication", "code": "lease_lost", "params": {}}


def _wire_rows(plans: Mapping[str, Mapping[str, object]]) -> tuple[Mapping[str, object], ...]:
    return tuple(
        {
            "frame_id": frame_id,
            "page_n": page_n,
            "gzip": artifact.gzip,
            "etag": artifact.etag,
        }
        for frame_id, plan in plans.items()
        for page_n, artifact in wire_artifacts(plan).items()
    )


def with_artifacts(composed: Composed) -> Composed:
    plans = composed.page_plans or {}
    rows = _wire_rows(plans)
    picture_assets = manifest_assets(plans, composed.picture_rows)
    manifest = build_artifact_manifest(
        edition={
            "id": composed.edition_id,
            "paper_id": composed.profile_id,
            "number": composed.number,
            "local_date": composed.local_date,
            "composed_at": composed.composed_at,
            "trigger": composed.trigger,
            "scheduled_slot": composed.scheduled_slot,
        },
        style_snapshot=composed.frozen_layout,
        source_snapshot=composed.frozen_sources,
        composition_version=composed.composer_version,
        plan_schema_version=PLAN_SCHEMA_VERSION,
        renderer_version=RENDERER_VERSION,
        page_plans=plans,
        wire_artifacts=rows,
        fonts=composed.font_records,
        item_rows=composed.item_rows,
        inclusions=composed.inclusions,
        retention=composed.retention,
        picture_assets=picture_assets,
    )
    return replace(composed, wire_rows=rows, artifact_manifest=manifest)


def composed_from_run(
    run: CuratedRun,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    now: datetime,
    trigger: str,
    slot: datetime | None = None,
    publish: bool = True,
) -> Composed:
    plans = run.plans
    rows = item_rows(edition_id=run.edition_id, user_id=user_id, plans=plans)
    inclusions = inclusion_rows(rows=rows, plans=plans)
    composed = Composed(
        edition_id=run.edition_id,
        profile_id=profile_id,
        user_id=user_id,
        number=run.number,
        local_date=run.local_date,
        composed_at=now,
        trigger=trigger,
        frozen_layout=run.frozen_layout,
        frozen_sources=run.frozen_sources,
        composer_version=run.version,
        item_rows=rows,
        inclusions=tuple(inclusions),
        scheduled_slot=slot,
        cut_rows=[],
        window_cuts=0,
        seen_cuts=0,
        page_count=run.page_count,
        ceiling_cuts=0,
        geometry={},
        type_spec={},
        composer_plan=composer_plan(plans, run.left_out),
        font_records=run.font_records,
        page_plans=stored_plans(plans),
        evaluation_key=evaluation_key(run.frozen_layout, run.frozen_sources),
    )
    if not publish:
        return replace(composed, wire_rows=_wire_rows(composed.page_plans or {}))
    return with_artifacts(composed)


async def release_read(session: AsyncSession) -> None:
    if session.in_transaction() and not session.in_nested_transaction():
        await session.commit()


async def begin_snapshot(session: AsyncSession) -> None:
    if session.in_nested_transaction():
        return
    if session.in_transaction():
        await session.commit()
    await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))


async def fence_is_current(
    session: AsyncSession, *, fence: tuple[int, str, int], user_id: uuid.UUID
) -> bool:
    return await IngestAttemptRepository(session, user_id=user_id).attempt_is_current(fence)


def _stale_conflict(error: IntegrityError) -> bool:
    orig = getattr(error, "orig", None)
    if getattr(orig, "sqlstate", None) != "23505":
        return False
    diag = getattr(orig, "diag", None)
    name = getattr(diag, "constraint_name", None) or getattr(orig, "constraint_name", None)
    return name in {"editions_paper_id_number_key", "publication_requests_pkey"}


async def plan_once(
    service: ComposeService,
    profile_id: uuid.UUID,
    *,
    user_id: uuid.UUID | None = None,
    now: datetime,
    trigger: str,
    slot: datetime | None = None,
    pinned_timezone: str | None = None,
    layout: Mapping[str, object] | None = None,
    fullest: bool = False,
    sketch: bool = False,
    subject: str | None = None,
    followed: Style | None = None,
) -> Composed:
    from app.services.curated_compose import CuratedQuestionRefused

    if sketch:
        raise CuratedQuestionRefused("sketch")
    if layout is not None:
        raise CuratedQuestionRefused("layout")
    if fullest and subject is None:
        raise CuratedQuestionRefused("fullest")
    session = service._session
    owner = user_id or getattr(service, "_user_id", None)
    owned = owner if owner is not None else await owner_for(session, profile_id)
    await begin_snapshot(session)
    profile = await read_profile(session, profile_id=profile_id, user_id=owned)
    curated = CuratedComposeService(session, user_id=owned)
    inputs = await capture_inputs(
        curated,
        profile=profile,
        now=now,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
    )
    await release_read(session)
    run = await compose_run(
        curated,
        inputs,
        now=now,
        fullest_desk=subject if fullest else None,
        followed=followed,
        on_stage=service._on_stage,
    )
    return composed_from_run(
        run,
        profile_id=profile.id,
        user_id=owned,
        now=now,
        trigger=trigger,
        slot=slot,
        publish=False,
    )


async def _compose_attempt(
    service: ComposeService,
    *,
    profile_id: uuid.UUID,
    owned: uuid.UUID,
    composed: Composed,
    fingerprint: str,
    now: datetime,
    trigger: str,
    slot: datetime | None,
    pinned_timezone: str | None,
    request_key: str | None,
    fence: tuple[int, str, int] | None,
    on_publish: Callable[[AsyncSession], Awaitable[None]] | None,
) -> tuple[uuid.UUID | None, bool]:
    session = service._session
    locked = await read_profile(session, profile_id=profile_id, user_id=owned, lock=True)
    if fence is not None and not await fence_is_current(session, fence=fence, user_id=owned):
        raise PublicationLeaseLost()
    writes = EditionWriteRepo(session)
    if request_key is not None:
        prior = await writes.find_publication(
            user_id=owned, profile_id=profile_id, request_key=request_key
        )
        if prior is not None:
            await release_read(session)
            return prior, False
    number = await next_edition_number(session, profile_id=profile_id, user_id=owned)
    if number != composed.number:
        return None, True
    curated = CuratedComposeService(session, user_id=owned)
    fresh_number, fresh = await decision_fingerprint(
        curated,
        profile=locked,
        now=now,
        trigger=trigger,
        slot=slot,
        pinned_timezone=pinned_timezone,
    )
    if fresh_number != composed.number or fresh != fingerprint:
        return None, True
    edition_id = await write_edition(
        writes,
        composed,
        page_plans=EditionPagePlanRepo(session, user_id=owned),
    )
    if request_key is not None:
        await writes.record_publication(
            user_id=owned,
            profile_id=profile_id,
            request_key=request_key,
            edition_id=edition_id,
        )
    if on_publish is not None:
        await on_publish(session)
    return edition_id, False


async def compose_once(
    service: ComposeService,
    profile_id: uuid.UUID,
    *,
    user_id: uuid.UUID | None = None,
    now: datetime,
    trigger: str,
    request_key: str | None = None,
    after_plan: Callable[[Composed], Awaitable[None]] | None = None,
    slot: datetime | None = None,
    pinned_timezone: str | None = None,
    fence: tuple[int, str, int] | None = None,
    on_publish: Callable[[AsyncSession], Awaitable[None]] | None = None,
) -> uuid.UUID:
    session = service._session
    owner = user_id or getattr(service, "_user_id", None)
    owned = owner if owner is not None else await owner_for(session, profile_id)
    for attempt in range(1, MAX_PUBLISH_ATTEMPTS + 1):
        await begin_snapshot(session)
        if request_key is not None:
            prior = await EditionWriteRepo(session).find_publication(
                user_id=owned, profile_id=profile_id, request_key=request_key
            )
            if prior is not None:
                await release_read(session)
                return prior
        profile = await read_profile(session, profile_id=profile_id, user_id=owned)
        curated = CuratedComposeService(session, user_id=owned)
        inputs = await capture_inputs(
            curated,
            profile=profile,
            now=now,
            trigger=trigger,
            slot=slot,
            pinned_timezone=pinned_timezone,
        )
        await release_read(session)
        run = await compose_run(curated, inputs, now=now, on_stage=service._on_stage)
        composed = composed_from_run(
            run,
            profile_id=profile.id,
            user_id=owned,
            now=now,
            trigger=trigger,
            slot=slot,
            publish=False,
        )
        if after_plan is not None:
            await after_plan(composed)
            await release_read(session)
        composed = await bind_edition_pictures(composed)
        composed = with_artifacts(composed)
        if run.replay_basis is not None:
            bindings = rendition_bindings(composed.page_plans or {}, composed.picture_rows)
            recipe = build_editorial_recipe(
                run.replay_basis,
                edition_id=composed.edition_id,
                paper_id=profile.id,
                number=composed.number,
                local_date=composed.local_date,
                composed_at=composed.composed_at,
                trigger=edition_trigger(composed.trigger),
                scheduled_slot=composed.scheduled_slot,
                pinned_timezone=pinned_timezone,
                frozen_layout=composed.frozen_layout,
                frozen_sources=composed.frozen_sources,
                renditions=composed.picture_rows,
                rendition_bindings=bindings,
                engine_revision=engine_revision_for_publish(),
            )
            composed = replace(composed, replay_recipe=recipe.model_dump(mode="json"))
        try:
            edition, stale = await _compose_attempt(
                service,
                profile_id=profile_id,
                owned=owned,
                composed=composed,
                fingerprint=inputs.fingerprint,
                now=now,
                trigger=trigger,
                slot=slot,
                pinned_timezone=pinned_timezone,
                request_key=request_key,
                fence=fence,
                on_publish=on_publish,
            )
        except IntegrityError as error:
            if not _stale_conflict(error):
                raise
            await session.rollback()
            continue
        if stale:
            await session.rollback()
            if attempt == MAX_PUBLISH_ATTEMPTS:
                break
            continue
        if edition is None:
            raise PublicationStale(MAX_PUBLISH_ATTEMPTS)
        return edition
    raise PublicationStale(MAX_PUBLISH_ATTEMPTS)
