"""Strict v1 artifact manifests for test rows that only need a stored edition."""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any

from app.services.artifact_contract import PLAN_SCHEMA_VERSION, RENDERER_VERSION
from app.services.artifact_manifest import build_artifact_manifest


def minimal_manifest(
    *,
    edition_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int = 1,
    local_date: date | None = None,
    composed_at: datetime | None = None,
    trigger: str = "manual",
    composition_version: str | None = None,
    plan_schema_version: int | None = None,
    renderer_version: str | None = None,
    page_plans: Mapping[str, Mapping[str, object]] | None = None,
    wire_artifacts: Sequence[Mapping[str, object]] = (),
    item_rows: Sequence[Mapping[str, object]] = (),
    inclusions: Sequence[Mapping[str, object]] = (),
) -> dict[str, object]:
    composed = composed_at or datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
    schema = PLAN_SCHEMA_VERSION if plan_schema_version is None else plan_schema_version
    renderer = RENDERER_VERSION if renderer_version is None else renderer_version
    version = composition_version or f"curated/{schema}"
    return build_artifact_manifest(
        edition={
            "id": edition_id,
            "paper_id": paper_id,
            "number": number,
            "local_date": local_date or composed.date(),
            "composed_at": composed,
            "trigger": trigger,
            "scheduled_slot": None,
        },
        style_snapshot={},
        source_snapshot={},
        composition_version=version,
        plan_schema_version=schema,
        renderer_version=renderer,
        page_plans=page_plans or {},
        wire_artifacts=wire_artifacts,
        item_rows=item_rows,
        inclusions=inclusions,
        retention_mode="smart_clean",
    )


def manifest_json(**kwargs: Any) -> str:
    return json.dumps(minimal_manifest(**kwargs))


async def insert_edition_row(
    session: Any,
    *,
    edition_id: uuid.UUID,
    paper_id: uuid.UUID,
    user_id: uuid.UUID,
    number: int = 1,
    local_date: date | None = None,
    composed_at: datetime | None = None,
    trigger: str = "manual",
    composition_version: str = f"curated/{PLAN_SCHEMA_VERSION}",
    plan_schema_version: int = PLAN_SCHEMA_VERSION,
    renderer_version: str = RENDERER_VERSION,
    plan: object = "{}",
    plan_object: Mapping[str, object] | None = None,
    cut_counts: tuple[int, int] = (0, 0),
) -> uuid.UUID:
    from sqlalchemy import text

    composed_at = composed_at or datetime.now(UTC)
    local_date = local_date or composed_at.date()
    manifest = manifest_json(
        edition_id=edition_id,
        paper_id=paper_id,
        number=number,
        local_date=local_date,
        composed_at=composed_at,
        trigger=trigger,
        composition_version=composition_version,
        plan_schema_version=plan_schema_version,
        renderer_version=renderer_version,
        page_plans=plan_object,
    )
    params: dict[str, object] = {
        "e": edition_id,
        "p": paper_id,
        "u": user_id,
        "n": number,
        "d": local_date,
        "now": composed_at,
        "trigger": trigger,
        "cv": composition_version,
        "schema": plan_schema_version,
        "renderer": renderer_version,
        "m": manifest,
        "plan": plan if isinstance(plan, str) else json.dumps(plan),
        "cw": cut_counts[0],
        "cs": cut_counts[1],
    }
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count,"
            " cut_window_count, cut_seen_count)"
            " VALUES (:e, :p, :u, :n, :d, :now, :trigger, '{}'::jsonb, '{}'::jsonb,"
            " CAST(:plan AS jsonb), :cv, :schema, :renderer, CAST(:m AS jsonb), 1, :cw, :cs)"
        ),
        params,
    )
    return edition_id
