"""Publish-time and JSONB contract tests for artifact_manifest v1 (EX-3 #3, #4, #9, #12)."""

from __future__ import annotations

import hashlib
import json
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import artifact_contract
from app.services.account_export import export_account
from app.services.artifact_contract import (
    FONT_CSS_ASSET_ID,
    ArtifactMissing,
    json_digest,
    sha256_digest,
    validate_manifest,
)
from app.services.artifact_manifest import build_artifact_manifest, font_records
from app.services.compose import ComposeService
from app.services.jcs import jcs_bytes
from tests.edition_manifest_fixtures import (
    NOW,
    fixture_assets,
    seed_paper,
)
from tests.support import make_user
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
    assert healthy.json()["status"] == "verified"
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
    assert (await client.get(f"/v1/editions/{second_edition}/plan")).status_code == 503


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
        "schema_version": "14",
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
        plan_schema_version=14,
        renderer_version="page-plan/14",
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
