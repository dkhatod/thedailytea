"""Shared fixtures for frozen-manifest publish and reopen tests."""

from __future__ import annotations

import gzip
import json
import shutil
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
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
from app.services.reader_plan import PlanWire, wire_artifacts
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
        "schema_version": str(PLAN_SCHEMA_VERSION),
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
    extra_plans: Mapping[str, dict[str, Any]] | None = None,
    mutate_wires: Callable[[dict[str, dict[int, PlanWire]]], None] | None = None,
    number: int = 99,
    renderer_version: str = RENDERER_VERSION,
    plan_schema_version: int = PLAN_SCHEMA_VERSION,
    composition_version: str = "curated/14",
    retention_mode: str = "smart_clean",
    assets_root: ShippedAssets | None = None,
    edition_id: uuid.UUID | None = None,
) -> tuple[uuid.UUID, dict[str, Any]]:
    edition_id = edition_id or uuid.uuid4()
    plans = {frame_id: plan, **(extra_plans or {})}
    wires = {key: wire_artifacts(value) for key, value in plans.items()}
    if mutate_wires is not None:
        mutate_wires(wires)
    wire_rows = [
        {
            "frame_id": row_frame,
            "page_n": page_n,
            "gzip": artifact.gzip,
            "etag": artifact.etag,
        }
        for row_frame, frame_wires in wires.items()
        for page_n, artifact in frame_wires.items()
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
        page_plans=plans,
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
    for plan_frame, stored_plan in plans.items():
        await session.execute(
            text(
                "INSERT INTO edition_page_plans (edition_id, frame_id, user_id, page_plan)"
                " VALUES (:e, :f, :u, CAST(:plan AS jsonb))"
            ),
            {"e": edition_id, "f": plan_frame, "u": user_id, "plan": json.dumps(stored_plan)},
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
                "f": row["frame_id"],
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


def hand_plans(
    edition_id: uuid.UUID,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    plans: dict[str, dict[str, Any]] = {}
    expected: dict[str, dict[str, Any]] = {}
    for frame in ("a4", "phone"):
        pages = []
        projected_pages = []
        reading_order = []
        for page_n in (1, 2, 3):
            primitive = {
                "type": "text",
                "role": "body",
                "x_px": 10,
                "y_px": 20,
                "w_px": 100,
                "h_px": 30,
                "lines": [{"text": f"{frame} continuation page {page_n}"}],
                "block_index": 7,
                "line_index": 2,
            }
            pages.append(
                {
                    "n": page_n,
                    "role": "lead" if page_n == 1 else "continuation",
                    "section": "read",
                    "stock": "body",
                    "palette": "paper",
                    "primitives": [primitive],
                    "blocks": [],
                    "refs": [],
                    "desk": "hidden-desk-field",
                    "fit": {"hidden": True},
                }
            )
            projected_pages.append(
                {
                    "n": page_n,
                    "role": "lead" if page_n == 1 else "continuation",
                    "section": "read",
                    "stock": "body",
                    "palette": "paper",
                    "primitives": [
                        {
                            key: value
                            for key, value in primitive.items()
                            if key not in ("block_index", "line_index")
                        }
                    ],
                    "blocks": [],
                    "refs": [],
                }
            )
            reading_order.extend(
                [
                    {"index": 2 * (page_n - 1), "page_n": page_n},
                    {"index": 2 * (page_n - 1) + 1, "page_n": page_n},
                ]
            )
        plans[frame] = {
            "schema_version": str(PLAN_SCHEMA_VERSION),
            "edition_id": str(edition_id),
            "frame_id": frame,
            "palette": "paper",
            "print_palette": "paper",
            "pages": pages,
            "reading_order": reading_order,
            "provenance": {"hidden": True},
            "ledger": [],
            "badness": 0,
        }
        expected[frame] = {
            "schema_version": str(PLAN_SCHEMA_VERSION),
            "edition_id": str(edition_id),
            "frame_id": frame,
            "palette": "paper",
            "print_palette": "paper",
            "pages": projected_pages,
            "reading_order": reading_order,
            "page_count": 3,
        }
    return plans, expected


def expected_plan_slice(full: dict[str, Any], page: int | None) -> dict[str, Any]:
    if page is None:
        return full
    reading_order = full["reading_order"]
    pages = full["pages"]
    return {
        **{key: value for key, value in full.items() if key not in ("pages", "reading_order")},
        "reading_order": [row for row in reading_order if row["page_n"] == page],
        "pages": [row for row in pages if row["n"] == page],
    }


async def raw_get(
    client: httpx.AsyncClient,
    path: str,
    *,
    params: dict[str, str | int] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    async with client.stream("GET", path, params=params, headers=headers) as response:
        body = b"".join([chunk async for chunk in response.aiter_raw()])
        return response.status_code, dict(response.headers), body


async def capture_plan_representations(
    client: httpx.AsyncClient,
    edition_id: uuid.UUID,
    expected: dict[str, dict[str, Any]],
) -> dict[tuple[str, int | None, str, str], dict[str, Any]]:
    captured: dict[tuple[str, int | None, str, str], dict[str, Any]] = {}
    for frame in ("a4", "phone"):
        for page in (None, 1, 2):
            document = expected_plan_slice(expected[frame], page)
            canonical = json.dumps(
                document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
            envelope = {
                "edition_id": str(edition_id),
                "frame_id": frame,
                "schema_version": str(PLAN_SCHEMA_VERSION),
                "page_plan": document,
            }
            for kind in ("wire", "plan"):
                for encoding in ("gzip", "identity"):
                    if kind == "wire":
                        params: dict[str, str | int] = {"frame": frame, "encoding": encoding}
                        if page is not None:
                            params["page"] = page
                        path = f"/v1/editions/{edition_id}/plan/wire"
                        headers = {"accept-encoding": "identity"}
                    else:
                        params = {"frame": frame}
                        if page is not None:
                            params["page"] = page
                        path = f"/v1/editions/{edition_id}/plan"
                        headers = {"accept-encoding": encoding}
                    status, response_headers, body = await raw_get(
                        client, path, params=params, headers=headers
                    )
                    assert status == 200, body[:200]
                    assert response_headers["etag"].startswith('"')
                    if kind == "wire":
                        assert response_headers["x-plan-encoding"] == encoding
                        assert response_headers.get("content-encoding") is None
                    elif encoding == "gzip":
                        assert response_headers["content-encoding"] == "gzip"
                    else:
                        assert response_headers.get("content-encoding") is None
                    if kind == "wire" and encoding == "identity":
                        assert body == canonical
                    if kind == "plan" and encoding == "identity":
                        assert json.loads(body) == envelope
                    key = (frame, page, kind, encoding)
                    captured[key] = {
                        "path": path,
                        "params": params,
                        "headers": headers,
                        "body": body,
                        "etag": response_headers["etag"],
                    }
    for frame in ("a4", "phone"):
        for page in (None, 1, 2):
            wire_gzip = captured[(frame, page, "wire", "gzip")]
            wire_identity = captured[(frame, page, "wire", "identity")]
            plan_gzip = captured[(frame, page, "plan", "gzip")]
            plan_identity = captured[(frame, page, "plan", "identity")]
            assert gzip.decompress(wire_gzip["body"]) == wire_identity["body"]
            assert gzip.decompress(plan_gzip["body"]) == plan_identity["body"]
            assert wire_gzip["etag"] != wire_identity["etag"]
            assert plan_gzip["etag"] != plan_identity["etag"]
            assert json.loads(wire_identity["body"]) == expected_plan_slice(expected[frame], page)
            assert json.loads(plan_identity["body"])["page_plan"] == expected_plan_slice(
                expected[frame], page
            )
    return captured
