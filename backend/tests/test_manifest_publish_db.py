"""Publish-time and JSONB contract tests for artifact_manifest v1 (EX-3 #3, #4, #9, #12)."""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest
from scripts.backup.edition import verify_edition_payload
from scripts.backup.manifest import EditionReopenFailed
from scripts.db_backup import backup_database, restore_drill
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.db import Database
from app.repositories.edition_writes import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.services import artifact_contract, reader_plan
from app.services.account_export import export_account
from app.services.artifact_contract import (
    FONT_CSS_ASSET_ID,
    PLAN_SCHEMA_VERSION,
    RENDERER_VERSION,
    ArtifactMissing,
    ManifestInvalid,
    json_digest,
    sha256_digest,
    validate_manifest,
)
from app.services.artifact_manifest import build_artifact_manifest, font_records
from app.services.compose import ComposeService
from app.services.edition_publish import write_edition
from app.services.jcs import jcs_bytes
from tests.db_server import migrate, scratch_database
from tests.edition_manifest_fixtures import (
    NOW,
    capture_plan_representations,
    fixture_assets,
    hand_plans,
    insert_synthetic_edition,
    raw_get,
    seed_paper,
    simple_plan,
)
from tests.fixtures_app import app_client
from tests.support import app_settings, make_user
from tests.test_edition_plan_api import auth

pytestmark = pytest.mark.slow


async def _counts(session: AsyncSession, user_id: uuid.UUID) -> tuple[int, int, int]:
    row = await session.execute(
        text(
            "SELECT (SELECT count(*) FROM editions WHERE user_id = :u),"
            " (SELECT count(*) FROM edition_page_plans WHERE user_id = :u),"
            " (SELECT count(*) FROM edition_plan_wire WHERE user_id = :u)"
        ),
        {"u": user_id},
    )
    values = row.one()
    return int(values[0]), int(values[1]), int(values[2])


async def test_publish_fails_closed_on_missing_or_changed_shipped_asset(
    session: AsyncSession, tmp_path, monkeypatch
) -> None:
    assets = fixture_assets(tmp_path)
    monkeypatch.setattr(artifact_contract, "SHIPPED_ASSETS", assets)
    user = await make_user(session)
    profile_id = await seed_paper(session, user_id=user)
    font_path = assets.root / "frontend/static/fonts/curated/newsreader-400-opsz16.woff2"
    licence_path = assets.root / "frontend/static/fonts/licenses/OFL-newsreader.txt"
    css_path = assets.root / FONT_CSS_ASSET_ID
    originals = {path: path.read_bytes() for path in (font_path, licence_path, css_path)}
    for path in (font_path, licence_path, css_path):
        original = originals[path]
        path.unlink()
        with pytest.raises(ArtifactMissing) as raised:
            await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
        assert raised.value.code == "artifact_missing"
        await session.rollback()
        assert await _counts(session, user) == (0, 0, 0)
        flipped = bytes([original[0] ^ 0xFF]) + original[1:]
        path.write_bytes(flipped)
        with pytest.raises(ArtifactMissing) as raised:
            await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
        assert raised.value.code == "artifact_missing"
        await session.rollback()
        assert await _counts(session, user) == (0, 0, 0)
        path.write_bytes(original)
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    manifest = await session.scalar(
        text("SELECT artifact_manifest FROM editions WHERE id = :e AND user_id = :u"),
        {"e": edition_id, "u": user},
    )
    validate_manifest(manifest)
    fonts = {row["file"]: row for row in manifest["fonts"] if row.get("file")}
    for row in fonts.values():
        path = assets.root / "frontend/static/fonts/curated" / row["file"]
        body = path.read_bytes()
        assert row["digest"] == sha256_digest(body)
        assert row["size"] == len(body)
    css_entry = manifest["style_assets"][0]
    assert css_entry["digest"] == sha256_digest(originals[css_path])
    assert css_entry["size"] == len(originals[css_path])
    assert fonts["newsreader-400-opsz16.woff2"]["licence"]["digest"] == sha256_digest(
        originals[licence_path]
    )


async def test_manifest_parts_match_stored_plan_and_wire_exactly(
    session: AsyncSession, tmp_path, monkeypatch, client: httpx.AsyncClient
) -> None:
    assets = fixture_assets(tmp_path)
    monkeypatch.setattr(artifact_contract, "SHIPPED_ASSETS", assets)
    user = await make_user(session)
    profile_id = await seed_paper(session, user_id=user)
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    manifest = await session.scalar(
        text("SELECT artifact_manifest FROM editions WHERE id = :e AND user_id = :u"),
        {"e": edition_id, "u": user},
    )
    validate_manifest(manifest)
    plans = {
        r["frame_id"]: r["page_plan"]
        for r in (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan FROM edition_page_plans"
                    " WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": user},
            )
        ).mappings()
    }
    wires = {
        (r["frame_id"], r["page_n"]): (bytes(r["gzip"]), r["etag"])
        for r in (
            await session.execute(
                text(
                    "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                    " WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": user},
            )
        ).mappings()
    }
    descriptor_keys = set()
    for part in manifest["parts"]:
        if part["role"] == "plan":
            encoded = jcs_bytes(plans[part["frame"]])
            assert part["digest"] == sha256_digest(encoded)
            assert part["size"] == len(encoded)
            descriptor_keys.add(("plan", part["frame"], -1))
        else:
            payload, _etag = wires[(part["frame"], part["page_n"])]
            assert part["digest"] == sha256_digest(payload)
            assert part["size"] == len(payload)
            descriptor_keys.add(("wire", part["frame"], part["page_n"]))
    expected_keys = {("plan", frame, -1) for frame in plans} | {
        ("wire", frame, page_n) for frame, page_n in wires
    }
    assert descriptor_keys == expected_keys
    await auth(client, session, user)
    healthy = await client.get(f"/v1/editions/{edition_id}/verify")
    assert healthy.status_code == 200
    assert healthy.json()["status"] == "verified", healthy.json()["failures"]
    assert healthy.json()["verified"] is True
    await session.execute(
        text(
            "DELETE FROM edition_plan_wire WHERE edition_id = :e AND frame_id = 'a4' AND page_n = 1"
        ),
        {"e": edition_id},
    )
    await session.commit()
    report = await client.get(f"/v1/editions/{edition_id}/verify")
    assert report.status_code == 200
    assert report.json()["status"] == "failed"
    failures = report.json()["failures"]
    assert any(
        failure["kind"] == "part"
        and failure["code"] == "missing"
        and failure["frame"] == "a4"
        and failure["page_n"] == 1
        for failure in failures
    )
    missing = await client.get(
        f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4", "page": 1}
    )
    assert missing.status_code == 503
    assert missing.json()["code"] == "edition_artifact_unavailable"
    await session.execute(
        text(
            "INSERT INTO edition_plan_wire (edition_id, frame_id, user_id, page_n, gzip, etag)"
            " VALUES (:e, 'a4', :u, 999, CAST(:g AS bytea), :etag)"
        ),
        {"e": edition_id, "u": user, "g": b"extra", "etag": '"extra"'},
    )
    await session.commit()
    report = await client.get(f"/v1/editions/{edition_id}/verify")
    assert any(
        failure["kind"] == "part" and failure["code"] == "extra_wire" and failure["page_n"] == 999
        for failure in report.json()["failures"]
    )
    second = await make_user(session)
    second_paper = await seed_paper(session, user_id=second, entries=2)
    second_edition = await ComposeService(session).compose(second_paper, now=NOW, trigger="manual")
    await session.commit()
    stored_plan = (
        await session.execute(
            text(
                "SELECT page_plan FROM edition_page_plans"
                " WHERE edition_id = :e AND user_id = :u AND frame_id = 'a4'"
            ),
            {"e": second_edition, "u": second},
        )
    ).scalar_one()
    stored_plan["pages"] = []
    await session.execute(
        text(
            "DELETE FROM edition_page_plans WHERE edition_id = :e AND frame_id = 'a4'"
            " AND user_id = :u"
        ),
        {"e": second_edition, "u": second},
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, frame_id, user_id, page_plan)"
            " VALUES (:e, 'a4', :u, CAST(:plan AS jsonb))"
        ),
        {"e": second_edition, "u": second, "plan": json.dumps(stored_plan)},
    )
    await session.commit()
    await auth(client, session, second)
    tampered = await client.get(f"/v1/editions/{second_edition}/verify")
    assert tampered.status_code == 200
    assert any(
        failure["kind"] == "part" and failure["code"] == "digest_mismatch"
        for failure in tampered.json()["failures"]
    )
    served = await client.get(f"/v1/editions/{second_edition}/plan")
    assert served.status_code == 200
    assert served.json()["page_plan"]["pages"]


def _independent_canonical(value: object) -> bytes:
    if value is None:
        return b"null"
    if value is True:
        return b"true"
    if value is False:
        return b"false"
    if isinstance(value, (int, float)):
        if isinstance(value, float):
            text_value = repr(value)
            if text_value.endswith(".0"):
                return text_value[:-2].encode()
        return str(value).encode()
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False).encode()
    if isinstance(value, list):
        return b"[" + b",".join(_independent_canonical(item) for item in value) + b"]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        return (
            b"{"
            + b",".join(
                _independent_canonical(key) + b":" + _independent_canonical(value[key])
                for key in keys
            )
            + b"}"
        )
    raise TypeError(type(value))


async def test_manifest_and_plan_survive_jsonb_roundtrip(
    session: AsyncSession, tmp_path, monkeypatch
) -> None:
    assets = fixture_assets(tmp_path)
    monkeypatch.setattr(artifact_contract, "SHIPPED_ASSETS", assets)
    user = await make_user(session)
    paper_id = await seed_paper(session, user_id=user)
    edition_id = uuid.uuid4()
    plan = {
        "schema_version": "15",
        "edition_id": str(edition_id),
        "frame_id": "a4",
        "page_count": 1,
        "scale": 83.0,
        "label": "tea ☕ 東京 😀",
        "pages": [{"n": 1, "primitives": []}],
    }
    manifest = build_artifact_manifest(
        edition={
            "id": edition_id,
            "paper_id": paper_id,
            "number": 1,
            "local_date": NOW.date(),
            "composed_at": NOW,
            "trigger": "manual",
            "scheduled_slot": None,
        },
        style_snapshot={"camelKey": 1, "snake_key": "two"},
        source_snapshot={"items": ["one"]},
        composition_version="curated/14",
        plan_schema_version=15,
        renderer_version="page-plan/15",
        page_plans={"a4": plan},
        wire_artifacts=[{"frame_id": "a4", "page_n": 0, "gzip": b"g", "etag": '"e"'}],
        fonts=font_records(__import__("app.curated.styles", fromlist=["load_style"]).load_style()),
        assets_root=assets,
    )
    stored_plan = await session.scalar(
        text("SELECT CAST(:value AS jsonb)"), {"value": json.dumps(plan, ensure_ascii=False)}
    )
    assert jcs_bytes(stored_plan) == jcs_bytes(plan)
    assert json_digest(stored_plan) == json_digest(plan)
    stored_manifest = await session.scalar(
        text("SELECT CAST(:value AS jsonb)"), {"value": json.dumps(manifest, ensure_ascii=False)}
    )
    validate_manifest(stored_manifest)
    body = {key: value for key, value in stored_manifest.items() if key != "manifest_digest"}
    expected = "sha256:" + hashlib.sha256(_independent_canonical(body)).hexdigest()
    assert stored_manifest["manifest_digest"] == expected
    assert stored_manifest["manifest_digest"] == manifest["manifest_digest"]


async def test_account_export_contains_verified_manifest_without_secrets(
    session: AsyncSession, tmp_path, monkeypatch
) -> None:
    assets = fixture_assets(tmp_path)
    monkeypatch.setattr(artifact_contract, "SHIPPED_ASSETS", assets)
    user = await make_user(session)
    profile_id = await seed_paper(session, user_id=user)
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    secret = f"SUPER_SECRET_SESSION_TOKEN_{uuid.uuid4().hex}"
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), now() + interval '1 day')"
        ),
        {"u": user, "h": secret.encode()},
    )
    await session.commit()
    exported = await export_account(session, user_id=user)
    text_dump = json.dumps(exported, default=str, ensure_ascii=False)
    assert secret not in text_dump
    for marker in ("token_hash", "password_hash", "secrets_encrypted", "token=", "sig="):
        assert marker not in text_dump
    artifacts = exported["artifacts"]
    assert len(artifacts) == 1
    manifest = artifacts[0]["manifest"]
    assert manifest["manifest_version"] == 1
    assert manifest["manifest_digest"].startswith("sha256:")
    validate_manifest(manifest)
    assert str(artifacts[0]["edition_id"]) == str(edition_id)
    assert "manifest" in artifacts[0] and artifacts[0]["page_plans"]


def _two_page_plan(edition_id: uuid.UUID) -> dict[str, object]:
    plan = simple_plan(edition_id, "a4")
    plan["pages"].append(
        {
            "n": 2,
            "role": "continuation",
            "primitives": [
                {
                    "type": "text",
                    "role": "body",
                    "x_px": 0,
                    "y_px": 40,
                    "w_px": 100,
                    "h_px": 20,
                    "lines": ["page two continuation"],
                }
            ],
        }
    )
    return plan


async def test_crossed_wire_refused_at_sealing_and_audit_while_drill_rejects(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    planned = await ComposeService(session, user_id=owner).plan(
        paper_id, user_id=owner, now=NOW, trigger="manual"
    )
    by_key: dict[tuple[str, int], Mapping[str, object]] = {}
    for row in planned.wire_rows:
        page_n = row["page_n"]
        assert isinstance(page_n, int) and not isinstance(page_n, bool)
        by_key[(str(row["frame_id"]), page_n)] = row
    assert ("a4", 1) in by_key and ("a4", 2) in by_key
    donor = by_key[("a4", 1)]
    swapped = [
        {
            **row,
            "gzip": donor["gzip"],
            "etag": donor["etag"],
        }
        if str(row["frame_id"]) == "a4" and row["page_n"] == 2
        else dict(row)
        for row in planned.wire_rows
    ]
    manifest = build_artifact_manifest(
        edition={
            "id": planned.edition_id,
            "paper_id": planned.profile_id,
            "number": planned.number,
            "local_date": planned.local_date,
            "composed_at": planned.composed_at,
            "trigger": planned.trigger,
            "scheduled_slot": planned.scheduled_slot,
        },
        style_snapshot=planned.frozen_layout,
        source_snapshot=planned.frozen_sources,
        composition_version=planned.composer_version,
        plan_schema_version=PLAN_SCHEMA_VERSION,
        renderer_version=RENDERER_VERSION,
        page_plans=planned.page_plans or {},
        wire_artifacts=swapped,
        fonts=planned.font_records,
        item_rows=planned.item_rows,
        inclusions=planned.inclusions,
        retention=planned.retention,
    )
    candidate = replace(planned, wire_rows=tuple(swapped), artifact_manifest=manifest)
    with pytest.raises(ManifestInvalid) as raised:
        await write_edition(
            EditionWriteRepo(session),
            candidate,
            page_plans=EditionPagePlanRepo(session, user_id=owner),
        )
    assert raised.value.failure == "parts_mismatch"
    assert raised.value.params.get("failure") == "wire_mismatch"
    await session.rollback()
    assert await _counts(session, owner) == (0, 0, 0)

    crossed_id = uuid.uuid4()
    plan = _two_page_plan(crossed_id)
    stored_id, stored_manifest = await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        edition_id=crossed_id,
        number=120,
        mutate_wires=lambda wires: wires["a4"].__setitem__(2, wires["a4"][1]),
    )
    await session.commit()
    await auth(client, session, owner)
    report = await client.get(f"/v1/editions/{stored_id}/verify")
    assert report.status_code == 200
    body = report.json()
    assert body["status"] == "failed" and body["verified"] is False
    assert any(
        failure["kind"] == "part"
        and failure["code"] == "wire_mismatch"
        and failure["frame"] == "a4"
        and failure["page_n"] == 2
        for failure in body["failures"]
    ), body
    wire_rows = [
        dict(row)
        for row in (
            await session.execute(
                text(
                    "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                    " WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": stored_id, "u": owner},
            )
        ).mappings()
    ]
    stored_wires = {
        (str(row["frame_id"]), int(row["page_n"])): (bytes(row["gzip"]), str(row["etag"]))
        for row in wire_rows
    }
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=stored_manifest,
            plans={"a4": plan},
            wires=stored_wires,
            assets={},
            edition_id=str(stored_id),
            paper_id=str(paper_id),
        )


async def test_restored_plan_representations_match_raw_bytes_etags_and_route(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not (shutil.which("pg_dump") and shutil.which("pg_restore")):
        pytest.skip("pg_dump/pg_restore not installed")
    suffix = uuid.uuid4().hex[:12]
    edition_id = uuid.uuid4()
    plans, expected = hand_plans(edition_id)
    before: dict[tuple[str, int | None, str, str], dict[str, Any]] = {}
    with scratch_database(f"tt_edition_proof_src_{suffix}") as source_url:
        migrated = migrate(source_url, "upgrade", "head")
        assert migrated.returncode == 0, migrated.stderr
        source_str = source_url.render_as_string(hide_password=False)
        monkeypatch.setenv("TEST_DATABASE_URL", source_str)
        source_db = Database(app_settings())
        try:
            async with app_client(source_db) as source_client:
                async with source_db.session_factory() as source_session:
                    owner = await make_user(source_session)
                    paper_id = await seed_paper(source_session, user_id=owner)
                    await insert_synthetic_edition(
                        source_session,
                        user_id=owner,
                        paper_id=paper_id,
                        plan=plans["a4"],
                        extra_plans={"phone": plans["phone"]},
                        edition_id=edition_id,
                        number=130,
                    )
                    await source_session.commit()
                    await auth(source_client, source_session, owner)
                before = await capture_plan_representations(source_client, edition_id, expected)
                source_verify = await source_client.get(f"/v1/editions/{edition_id}/verify")
                assert source_verify.json()["status"] == "verified", source_verify.json()[
                    "failures"
                ]
        finally:
            await source_db.dispose()
        settings = Settings(
            database_url=source_str,
            secrets_key="k" * MIN_SECRETS_KEY_BYTES,
            environment="development",
            db_backup_dir=tmp_path / "backups",
            db_backup_verify_after_dump=True,
            test_database_url=None,
        )
        backup = backup_database(settings)
        with scratch_database(f"tdt_restore_{suffix}") as restore_url:
            restore_str = restore_url.render_as_string(hide_password=False)
            restored_drill = restore_drill(backup.manifest_path, settings, scratch_url=restore_str)
            assert restored_drill.readback.edition is not None
            assert restored_drill.readback.edition.edition_id == str(edition_id)
            assert restored_drill.readback.edition.frames == 2
            assert restored_drill.readback.edition.pages == 6

            def impossible(*_args: object, **_kwargs: object) -> object:
                raise AssertionError("restore must not compose")

            monkeypatch.setattr("app.services.compose_publication.compose_once", impossible)
            monkeypatch.setattr("app.services.edition_publish.write_edition", impossible)
            monkeypatch.setattr(
                "app.services.artifact_manifest.build_artifact_manifest", impossible
            )
            monkeypatch.setenv("TEST_DATABASE_URL", restore_str)
            restored_db = Database(app_settings())
            try:
                async with app_client(restored_db) as restored_client:
                    async with restored_db.session_factory() as restored_session:
                        await auth(restored_client, restored_session, owner)
                    after = await capture_plan_representations(
                        restored_client, edition_id, expected
                    )
                    for key, prior in before.items():
                        current = after[key]
                        assert current["body"] == prior["body"]
                        assert current["etag"] == prior["etag"]
                        status, response_headers, body = await raw_get(
                            restored_client,
                            str(prior["path"]),
                            params=prior["params"],
                            headers={**prior["headers"], "if-none-match": str(prior["etag"])},
                        )
                        assert status == 304
                        assert body == b""
                        assert response_headers["etag"] == prior["etag"]
                    for path in (
                        f"/v1/editions/{edition_id}/plan",
                        f"/v1/editions/{edition_id}/plan/wire",
                    ):
                        missing = await restored_client.get(
                            path, params={"frame": "tall", "page": 1}
                        )
                        assert missing.status_code == 404
                        assert missing.json()["code"] == "not_found"
                    restored_verify = await restored_client.get(f"/v1/editions/{edition_id}/verify")
                    assert restored_verify.json()["status"] == "verified", restored_verify.json()
            finally:
                await restored_db.dispose()


async def test_a_frozen_pre_custody_picture_wire_still_verifies(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    edition_id = uuid.uuid4()
    plan = simple_plan(edition_id, picture="https://example.test/photo.jpg")
    plan["pages"][0]["primitives"][1]["picture_rendition"] = {
        "w_px": 1500,
        "h_px": 1000,
        "box_px": [100, 80],
        "content_box": None,
    }

    def frozen_pre_custody_wires(wires: dict[str, dict[int, reader_plan.PlanWire]]) -> None:
        projected = reader_plan.reader_plan(plan)
        for page in projected["pages"]:
            for primitive in page.get("primitives", []):
                primitive.pop("picture_rendition", None)
        full = reader_plan.json_bytes(projected)
        packed = reader_plan.gzip_bytes(full)
        wires["a4"][0] = reader_plan.PlanWire(gzip=packed, etag=reader_plan.etag_for(packed))
        for page in projected["pages"]:
            sliced = reader_plan.slice_plan(projected, page["n"])
            assert sliced is not None
            body = reader_plan.json_bytes(sliced)
            packed = reader_plan.gzip_bytes(body)
            wires["a4"][page["n"]] = reader_plan.PlanWire(
                gzip=packed, etag=reader_plan.etag_for(packed)
            )

    stored_id, _ = await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        number=121,
        edition_id=edition_id,
        mutate_wires=frozen_pre_custody_wires,
    )
    await session.commit()
    await auth(client, session, owner)
    report = await client.get(f"/v1/editions/{stored_id}/verify")
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["status"] == "verified" and body["verified"] is True, body
    assert body["failures"] == []
    plan_response = await client.get(
        f"/v1/editions/{stored_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert plan_response.status_code == 200, plan_response.text
    wire_plan = plan_response.json()["page_plan"]
    assert "picture_rendition" not in wire_plan["pages"][0]["primitives"][1]
