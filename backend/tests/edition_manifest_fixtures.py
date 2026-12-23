"""Shared fixtures for frozen-manifest publish and reopen tests."""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.styles import load_style
from app.services.artifact_contract import (
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    ShippedAssets,
    compute_manifest_digest,
)
from app.services.artifact_manifest import build_artifact_manifest, font_records
from app.services.compose import ComposeService
from app.services.reader_plan import wire_artifacts
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


def fixture_assets(tmp_path: Path) -> ShippedAssets:
    root = tmp_path / "assets"
    shutil.copytree(
        ROOT / "frontend/static/fonts/curated",
        root / "frontend/static/fonts/curated",
    )
    shutil.copytree(
        ROOT / "frontend/static/fonts/licenses",
        root / "frontend/static/fonts/licenses",
    )
    css_target = root / "frontend/src/lib/curated/curated-fonts.css"
    css_target.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "frontend/src/lib/curated/curated-fonts.css", css_target)
    return ShippedAssets(root=root)


def payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def seed_paper(session: AsyncSession, *, user_id: uuid.UUID, entries: int = 3) -> uuid.UUID:
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    for index in range(entries):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=payload(title),
        )
    await session.flush()
    return profile_id


async def publish_edition(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID]:
    profile_id = await seed_paper(session, user_id=user_id)
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    return edition_id, profile_id


def simple_plan(
    edition_id: uuid.UUID, frame_id: str = "a4", *, picture: str | None = None
) -> dict[str, Any]:
    primitive: dict[str, object] = {
        "type": "text",
        "role": "title",
        "x_px": 0,
        "y_px": 0,
        "w_px": 100,
        "h_px": 20,
    }
    primitives: list[dict[str, object]] = [primitive]
    if picture is not None:
        primitives.append(
            {
                "type": "picture",
                "src": picture,
                "x_px": 0,
                "y_px": 30,
                "w_px": 100,
                "h_px": 80,
            }
        )
    return {
        "schema_version": "14",
        "edition_id": str(edition_id),
        "frame_id": frame_id,
        "page_count": 1,
        "pages": [{"n": 1, "role": "contents", "primitives": primitives}],
    }


async def insert_synthetic_edition(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    plan: dict[str, Any],
    frame_id: str = "a4",
    number: int = 99,
    renderer_version: str = RENDERER_VERSION,
    plan_schema_version: int = PLAN_SCHEMA_VERSION,
    composition_version: str = "curated/14",
    retention_mode: str = "smart_clean",
    assets_root: ShippedAssets | None = None,
    edition_id: uuid.UUID | None = None,
) -> tuple[uuid.UUID, dict[str, Any]]:
    edition_id = edition_id or uuid.uuid4()
    wires = wire_artifacts(plan)
    wire_rows = [
        {
            "frame_id": frame_id,
            "page_n": page_n,
            "gzip": artifact.gzip,
            "etag": artifact.etag,
        }
        for page_n, artifact in wires.items()
    ]
    manifest = build_artifact_manifest(
        edition={
            "id": edition_id,
            "paper_id": paper_id,
            "number": number,
            "local_date": NOW.date(),
            "composed_at": NOW,
            "trigger": "manual",
            "scheduled_slot": None,
        },
        style_snapshot={},
        source_snapshot={},
        composition_version=composition_version,
        plan_schema_version=plan_schema_version,
        renderer_version=renderer_version,
        page_plans={frame_id: plan},
        wire_artifacts=wire_rows,
        fonts=font_records(load_style()),
        retention_mode=retention_mode,
        assets_root=assets_root,
    )
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count)"
            " VALUES (:e, :p, :u, :n, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, :cv, :schema, :renderer, CAST(:m AS jsonb), 1)"
        ),
        {
            "e": edition_id,
            "p": paper_id,
            "u": user_id,
            "n": number,
            "d": NOW.date(),
            "now": NOW,
            "cv": composition_version,
            "schema": plan_schema_version,
            "renderer": renderer_version,
            "m": json.dumps(manifest),
        },
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, frame_id, user_id, page_plan)"
            " VALUES (:e, :f, :u, CAST(:plan AS jsonb))"
        ),
        {"e": edition_id, "f": frame_id, "u": user_id, "plan": json.dumps(plan)},
    )
    for row in wire_rows:
        await session.execute(
            text(
                "INSERT INTO edition_plan_wire"
                " (edition_id, frame_id, user_id, page_n, gzip, etag)"
                " VALUES (:e, :f, :u, :p, CAST(:g AS bytea), :etag)"
            ),
            {
                "e": edition_id,
                "f": frame_id,
                "u": user_id,
                "p": row["page_n"],
                "g": row["gzip"],
                "etag": row["etag"],
            },
        )
    return edition_id, manifest


async def clone_edition(
    session: AsyncSession,
    *,
    source_edition_id: uuid.UUID,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int,
    mutate_manifest: Any = None,
    renderer_version: str | None = None,
    plan_schema_version: int | None = None,
    invalid_digest: bool = False,
) -> tuple[uuid.UUID, dict[str, Any]]:
    source = (
        (
            await session.execute(
                text("SELECT * FROM editions WHERE id = :e AND user_id = :u"),
                {"e": source_edition_id, "u": user_id},
            )
        )
        .mappings()
        .one()
    )
    manifest = json.loads(json.dumps(source["artifact_manifest"]))
    edition_id = uuid.uuid4()
    manifest["edition"]["id"] = str(edition_id)
    manifest["edition"]["paper_id"] = str(paper_id)
    manifest["edition"]["number"] = number
    if renderer_version is not None:
        manifest["contracts"]["renderer_version"] = renderer_version
    if plan_schema_version is not None:
        manifest["contracts"]["plan_schema_version"] = plan_schema_version
    if mutate_manifest is not None:
        mutate_manifest(manifest)
    if not invalid_digest:
        manifest["manifest_digest"] = compute_manifest_digest(manifest)
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, scheduled_slot, style_snapshot, source_snapshot, composition_plan,"
            " composition_version, plan_schema_version, renderer_version, artifact_manifest,"
            " cut_window_count, cut_seen_count, page_count, notes)"
            " SELECT :new_id, :paper_id, user_id, :number, local_date, composed_at, trigger,"
            " scheduled_slot, style_snapshot, source_snapshot, composition_plan,"
            " composition_version, COALESCE(:schema, plan_schema_version),"
            " COALESCE(:renderer, renderer_version), CAST(:manifest AS jsonb),"
            " cut_window_count, cut_seen_count, page_count, notes"
            " FROM editions WHERE id = :source AND user_id = :u"
        ),
        {
            "new_id": edition_id,
            "paper_id": paper_id,
            "number": number,
            "schema": plan_schema_version,
            "renderer": renderer_version,
            "manifest": json.dumps(manifest),
            "source": source_edition_id,
            "u": user_id,
        },
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, frame_id, user_id, page_plan)"
            " SELECT :new_id, frame_id, user_id, page_plan FROM edition_page_plans"
            " WHERE edition_id = :source AND user_id = :u"
        ),
        {"new_id": edition_id, "source": source_edition_id, "u": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO edition_plan_wire (edition_id, frame_id, user_id, page_n, gzip, etag)"
            " SELECT :new_id, frame_id, user_id, page_n, gzip, etag FROM edition_plan_wire"
            " WHERE edition_id = :source AND user_id = :u"
        ),
        {"new_id": edition_id, "source": source_edition_id, "u": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons)"
            " SELECT :new_id, user_id, rundown_group, position, item_version_id, reasons"
            " FROM edition_items WHERE edition_id = :source AND user_id = :u"
        ),
        {"new_id": edition_id, "source": source_edition_id, "u": user_id},
    )
    await session.commit()
    return edition_id, manifest
