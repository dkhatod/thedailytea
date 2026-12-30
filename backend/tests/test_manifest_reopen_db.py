"""Reopen, typed failure, provenance and erasure tests for artifact_manifest v1."""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from scripts.backup.assets import pinned_asset_sources
from scripts.backup.edition import load_edition_offline
from scripts.backup.manifest import BackupAsset, EditionReopenFailed, file_sha256
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import to_sync_url
from app.services import artifact_contract
from app.services.account_erase import erase_account
from tests.db_server import db_url
from tests.edition_manifest_fixtures import (
    ROOT,
    clone_edition,
    fixture_assets,
    insert_synthetic_edition,
    publish_edition,
    seed_paper,
    simple_plan,
)
from tests.support import make_user
from tests.test_edition_plan_api import auth

pytestmark = pytest.mark.slow


async def _problem(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["code"] == code
    assert body["request_id"] == response.headers["x-request-id"]
    assert "immutable" not in response.headers.get("cache-control", "")


async def test_owned_missing_wire_is_503_foreign_is_404(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    await session.execute(
        text("DELETE FROM edition_plan_wire WHERE edition_id = :e AND user_id = :u"),
        {"e": edition_id, "u": owner},
    )
    await session.commit()
    await auth(client, session, owner)
    missing = await client.get(
        f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4", "page": 1}
    )
    await _problem(missing, 503, "edition_artifact_unavailable")
    assert missing.json()["status"] == 503
    await session.execute(
        text(
            "DELETE FROM edition_page_plans WHERE edition_id = :e AND user_id = :u"
            " AND frame_id = 'a4'"
        ),
        {"e": edition_id, "u": owner},
    )
    await session.commit()
    missing_plan = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    await _problem(missing_plan, 503, "edition_artifact_unavailable")
    await auth(client, session, stranger)
    for path in (
        f"/v1/editions/{edition_id}",
        f"/v1/editions/{edition_id}/plan",
        f"/v1/editions/{edition_id}/plan/wire",
        f"/v1/editions/{edition_id}/verify",
        f"/v1/editions/{edition_id}/provenance",
        f"/v1/editions/{uuid.uuid4()}/plan",
        f"/v1/editions/{uuid.uuid4()}/verify",
    ):
        await _problem(await client.get(path), 404, "not_found")


async def test_warm_reader_requests_reuse_the_manifest_proof(
    session: AsyncSession, client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    await auth(client, session, owner)
    digest_calls = 0
    compute = artifact_contract.compute_manifest_digest

    def counting(value: Any) -> str:
        nonlocal digest_calls
        digest_calls += 1
        return compute(value)

    monkeypatch.setattr(artifact_contract, "compute_manifest_digest", counting)
    detail = await client.get(f"/v1/editions/{edition_id}")
    assert detail.status_code == 200, detail.text
    plan = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    assert plan.status_code == 200, plan.text
    assert digest_calls == 0


async def test_unsupported_renderer_is_503_and_never_falls_back(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, paper_id = await publish_edition(session, user_id=owner)
    unsupported, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=50,
        renderer_version="page-plan/11",
        plan_schema_version=11,
    )
    supported, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=51,
        renderer_version="page-plan/14",
        plan_schema_version=14,
    )
    await auth(client, session, owner)
    detail = await client.get(f"/v1/editions/{unsupported}")
    await _problem(detail, 503, "edition_renderer_unavailable")
    assert "Harbour" not in detail.text
    plan = await client.get(f"/v1/editions/{unsupported}/plan", params={"frame": "a4"})
    await _problem(plan, 503, "edition_renderer_unavailable")
    wire = await client.get(
        f"/v1/editions/{unsupported}/plan/wire", params={"frame": "a4", "page": 1}
    )
    await _problem(wire, 503, "edition_renderer_unavailable")
    old = await client.get(f"/v1/editions/{supported}/plan", params={"frame": "a4"})
    assert old.status_code == 200, old.text
    assert (await client.get(f"/v1/editions/{supported}")).status_code == 200
    await auth(client, session, stranger)
    await _problem(await client.get(f"/v1/editions/{unsupported}"), 404, "not_found")
    await _problem(
        await client.get(f"/v1/editions/{unsupported}/plan", params={"frame": "a4"}),
        404,
        "not_found",
    )


async def _refused_manifest_binding(
    client: httpx.AsyncClient, edition_id: uuid.UUID, code: str
) -> None:
    await _problem(await client.get(f"/v1/editions/{edition_id}"), 503, "edition_manifest_invalid")
    await _problem(
        await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"}),
        503,
        "edition_manifest_invalid",
    )
    await _problem(
        await client.get(f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4", "page": 1}),
        503,
        "edition_manifest_invalid",
    )
    await _problem(
        await client.get(f"/v1/editions/{edition_id}/provenance"),
        503,
        "edition_manifest_invalid",
    )
    report = await client.get(f"/v1/editions/{edition_id}/verify")
    assert report.status_code == 200, report.text
    body = report.json()
    assert body["status"] == "failed" and body["verified"] is False
    assert any(
        failure["kind"] == "manifest" and failure["code"] == code for failure in body["failures"]
    ), body


async def _same_404_for_foreign_and_missing(
    client: httpx.AsyncClient, owned: uuid.UUID, missing: uuid.UUID
) -> None:
    for suffix, params in (
        ("", {}),
        ("/plan", {"frame": "a4"}),
        ("/plan/wire", {"frame": "a4", "page": 1}),
        ("/verify", {}),
        ("/provenance", {}),
    ):
        responses = [
            await client.get(f"/v1/editions/{edition_id}{suffix}", params=params)
            for edition_id in (owned, missing)
        ]
        for response in responses:
            assert response.status_code == 404
            assert response.headers["content-type"].startswith("application/problem+json")
            assert response.json()["code"] == "not_found"


async def test_manifest_edition_and_paper_binding_refuses_mismatched_v1(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, paper_id = await publish_edition(session, user_id=owner)
    other_paper = await seed_paper(session, user_id=owner, entries=1)
    foreign_edition, foreign_paper = await publish_edition(session, user_id=stranger)
    await session.commit()
    sibling_id, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=80,
    )
    await auth(client, session, owner)
    assert (await client.get(f"/v1/editions/{sibling_id}/verify")).json()["verified"] is True
    assert (await client.get(f"/v1/editions/{sibling_id}")).status_code == 200
    assert (
        await client.get(f"/v1/editions/{sibling_id}/plan", params={"frame": "a4"})
    ).status_code == 200
    assert (await client.get(f"/v1/editions/{sibling_id}/provenance")).status_code == 200
    assert (await client.get(f"/v1/editions/{edition_id}/verify")).json()["status"] == "verified"
    mismatched: list[uuid.UUID] = []
    for number, target_edition in enumerate((sibling_id, foreign_edition, uuid.uuid4()), start=81):
        bad_id, _ = await clone_edition(
            session,
            source_edition_id=edition_id,
            user_id=owner,
            paper_id=paper_id,
            number=number,
            mutate_manifest=lambda manifest, target=target_edition: manifest["edition"].__setitem__(
                "id", str(target)
            ),
        )
        mismatched.append(bad_id)
        await _refused_manifest_binding(client, bad_id, "edition_mismatch")
    for number, target_paper in enumerate((other_paper, foreign_paper, uuid.uuid4()), start=91):
        bad_id, _ = await clone_edition(
            session,
            source_edition_id=edition_id,
            user_id=owner,
            paper_id=paper_id,
            number=number,
            mutate_manifest=lambda manifest, target=target_paper: manifest["edition"].__setitem__(
                "paper_id", str(target)
            ),
        )
        mismatched.append(bad_id)
        await _refused_manifest_binding(client, bad_id, "paper_mismatch")
    assets = {
        relative: BackupAsset(
            path=relative,
            sha256=file_sha256(path),
            bytes=path.stat().st_size,
        )
        for relative, path in pinned_asset_sources(ROOT)
    }
    engine = create_engine(to_sync_url(db_url()))
    try:
        with engine.connect() as connection:
            reopened = load_edition_offline(connection, assets=assets, edition_id=str(edition_id))
            assert reopened is not None and reopened.edition_id == str(edition_id)
            for bad_id in mismatched[:2]:
                with pytest.raises(EditionReopenFailed):
                    load_edition_offline(connection, assets=assets, edition_id=str(bad_id))
    finally:
        engine.dispose()
    await auth(client, session, stranger)
    assert (await client.get(f"/v1/editions/{foreign_edition}/verify")).json()[
        "status"
    ] == "verified"
    for bad_id in mismatched:
        await _same_404_for_foreign_and_missing(client, bad_id, uuid.uuid4())
    await auth(client, session, owner)


async def test_manifest_inclusion_reasons_and_absent_assets_controls(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    edition_id, paper_id = await publish_edition(session, user_id=owner)
    stored = await session.scalar(
        text("SELECT artifact_manifest FROM editions WHERE id = :e AND user_id = :u"),
        {"e": edition_id, "u": owner},
    )
    assert len(stored["inclusions"]) >= 2
    distinct = hashlib.sha256(b"swapped inclusion reason").hexdigest()

    def swap_reasons(manifest: dict[str, Any]) -> None:
        rows = manifest["inclusions"]
        first, second = rows[0]["reasons_digest"], rows[1]["reasons_digest"]
        if first == second:
            second = f"sha256:{distinct}"
        rows[0]["reasons_digest"], rows[1]["reasons_digest"] = second, first

    swapped_id, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=110,
        mutate_manifest=swap_reasons,
    )
    reference_id = uuid.uuid4()
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=simple_plan(reference_id, picture="https://img.test/reference.jpg"),
        edition_id=reference_id,
        number=111,
    )
    await session.commit()

    def require_missing_asset(manifest: dict[str, Any]) -> None:
        manifest["retention"]["mode"] = "permanent"
        body = b"absent-pinned-bytes"
        for row in manifest["assets"]:
            row["reference_only"] = False
            row["required"] = True
            row["mediaType"] = "image/jpeg"
            row["digest"] = f"sha256:{hashlib.sha256(body).hexdigest()}"
            row["size"] = len(body)

    required_id, _ = await clone_edition(
        session,
        source_edition_id=reference_id,
        user_id=owner,
        paper_id=paper_id,
        number=112,
        mutate_manifest=require_missing_asset,
    )
    await auth(client, session, owner)
    assert (await client.get(f"/v1/editions/{edition_id}/verify")).json()["status"] == "verified"
    swapped = (await client.get(f"/v1/editions/{swapped_id}/verify")).json()
    assert swapped["status"] == "failed" and swapped["verified"] is False
    assert any(
        failure["kind"] == "inclusions" and failure["code"] == "mismatch"
        for failure in swapped["failures"]
    ), swapped
    reference = await client.get(f"/v1/editions/{reference_id}/verify")
    assert reference.status_code == 200
    assert reference.json()["verified"] is True
    ref_plan = await client.get(f"/v1/editions/{reference_id}/plan", params={"frame": "a4"})
    assert ref_plan.status_code == 200
    required = (await client.get(f"/v1/editions/{required_id}/verify")).json()
    assert required["status"] == "failed" and required["verified"] is False
    assert any(
        failure["kind"] == "pinned_asset" and failure["code"] == "missing"
        for failure in required["failures"]
    ), required
    await _problem(
        await client.get(f"/v1/editions/{required_id}/plan", params={"frame": "a4"}),
        503,
        "edition_artifact_unavailable",
    )


async def test_font_byte_flip_and_manifest_tamper_fail_closed(
    session: AsyncSession, tmp_path, monkeypatch, client: httpx.AsyncClient, caplog
) -> None:
    assets = fixture_assets(tmp_path)
    monkeypatch.setattr(artifact_contract, "SHIPPED_ASSETS", assets)
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, paper_id = await publish_edition(session, user_id=owner)
    font_path = assets.root / "frontend/static/fonts/curated/newsreader-400-opsz16.woff2"
    original = font_path.read_bytes()
    font_path.write_bytes(bytes([original[0] ^ 0x01]) + original[1:])
    await auth(client, session, owner)
    caplog.clear()
    await _problem(
        await client.get(f"/v1/editions/{edition_id}"), 503, "edition_artifact_unavailable"
    )
    await _problem(
        await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"}),
        503,
        "edition_artifact_unavailable",
    )
    report = await client.get(f"/v1/editions/{edition_id}/verify")
    assert report.status_code == 200
    assert report.json()["status"] == "failed"
    assert any(
        failure["kind"] == "font"
        and failure["code"] == "digest_mismatch"
        and failure["asset"] == "newsreader-400-opsz16.woff2"
        for failure in report.json()["failures"]
    )
    assert "Harbour note" not in caplog.text
    font_path.write_bytes(original)
    assert (await client.get(f"/v1/editions/{edition_id}")).status_code == 200
    assert (
        await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    ).status_code == 200
    tampered, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=60,
        invalid_digest=True,
        mutate_manifest=lambda manifest: manifest["edition"].__setitem__("number", 61),
    )
    await _problem(await client.get(f"/v1/editions/{tampered}"), 503, "edition_manifest_invalid")
    await _problem(
        await client.get(f"/v1/editions/{tampered}/plan", params={"frame": "a4"}),
        503,
        "edition_manifest_invalid",
    )
    tampered_report = await client.get(f"/v1/editions/{tampered}/verify")
    assert tampered_report.status_code == 200
    assert any(
        failure["kind"] == "manifest" and failure["code"] == "manifest_digest_mismatch"
        for failure in tampered_report.json()["failures"]
    )
    await auth(client, session, stranger)
    await _problem(await client.get(f"/v1/editions/{tampered}"), 404, "not_found")


async def test_offline_reopen_after_composer_and_schema_bump(
    session: AsyncSession, monkeypatch, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    edition_id, paper_id = await publish_edition(session, user_id=owner)
    second = await make_user(session)
    second_edition, _ = await publish_edition(session, user_id=second)
    await auth(client, session, owner)

    def impossible(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("reopen must not compose or rebuild a manifest")

    monkeypatch.setattr("app.services.compose_publication.compose_once", impossible)
    monkeypatch.setattr("app.services.edition_publish.write_edition", impossible)
    monkeypatch.setattr("app.services.artifact_manifest.build_artifact_manifest", impossible)
    detail = await client.get(f"/v1/editions/{edition_id}")
    assert detail.status_code == 200
    a4 = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert a4.status_code == 200
    a4_body = a4.content
    a4_etag = a4.headers["etag"]
    wire = await client.get(
        f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4", "page": 1}
    )
    assert wire.status_code == 200
    wire_body, wire_etag = wire.content, wire.headers["etag"]
    phone = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "phone"})
    assert phone.status_code == 200
    again = await client.get(
        f"/v1/editions/{edition_id}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert again.content == a4_body and again.headers["etag"] == a4_etag
    again_wire = await client.get(
        f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4", "page": 1}
    )
    assert again_wire.content == wire_body and again_wire.headers["etag"] == wire_etag
    assert (await client.get(f"/v1/editions/{edition_id}/verify")).json()["status"] == "verified"

    n_minus_two, _ = await clone_edition(
        session,
        source_edition_id=edition_id,
        user_id=owner,
        paper_id=paper_id,
        number=70,
        renderer_version="page-plan/14",
        plan_schema_version=14,
    )
    old = await client.get(
        f"/v1/editions/{n_minus_two}/plan",
        params={"frame": "a4"},
        headers={"accept-encoding": "identity"},
    )
    assert old.status_code == 200, old.text
    old_wire = await client.get(
        f"/v1/editions/{n_minus_two}/plan/wire", params={"frame": "a4", "page": 1}
    )
    assert old_wire.status_code == 200
    assert old_wire.headers["etag"] == wire_etag
    assert (await client.get(f"/v1/editions/{n_minus_two}/verify")).json()["status"] == "verified"

    await auth(client, session, second)
    assert (await client.get(f"/v1/editions/{second_edition}/verify")).json()[
        "status"
    ] == "verified"
    phone_two = await client.get(f"/v1/editions/{second_edition}/plan", params={"frame": "phone"})
    assert phone_two.status_code == 200
    await auth(client, session, stranger)
    await _problem(
        await client.get(
            f"/v1/editions/{n_minus_two}/plan",
            params={"frame": "a4"},
            headers={"accept-encoding": "identity"},
        ),
        404,
        "not_found",
    )


async def test_reference_only_assets_never_fail_reopen_and_never_leak(
    session: AsyncSession, client: httpx.AsyncClient
) -> None:
    owner = await make_user(session)
    paper_id = await seed_paper(session, user_id=owner)
    edition_id = uuid.uuid4()
    signed = "https://user:pass@img.test/private.jpg?token=secret&sig=abc"
    plain = "https://img.test/plain.jpg"
    plan = simple_plan(edition_id, picture=signed)
    plan["pages"][0]["primitives"].append(
        {"type": "picture", "url": plain, "x_px": 0, "y_px": 120, "w_px": 100, "h_px": 80}
    )
    await insert_synthetic_edition(
        session,
        user_id=owner,
        paper_id=paper_id,
        plan=plan,
        edition_id=edition_id,
    )
    await session.commit()
    await auth(client, session, owner)
    detail = await client.get(f"/v1/editions/{edition_id}")
    assert detail.status_code == 200, detail.text
    plan_response = await client.get(f"/v1/editions/{edition_id}/plan", params={"frame": "a4"})
    assert plan_response.status_code == 200, plan_response.text
    wire = await client.get(
        f"/v1/editions/{edition_id}/plan/wire", params={"frame": "a4", "page": 1}
    )
    assert wire.status_code == 200
    report = await client.get(f"/v1/editions/{edition_id}/verify")
    assert report.status_code == 200
    assert report.json()["status"] == "verified"
    manifest = await session.scalar(
        text("SELECT artifact_manifest FROM editions WHERE id = :e AND user_id = :u"),
        {"e": edition_id, "u": owner},
    )
    assets = manifest["assets"]
    assert len(assets) == 2
    for row in assets:
        assert row["reference_only"] is True and row["required"] is False
        assert row["digest"] is None and row["mediaType"] is None and row["size"] is None
    dumped = json.dumps(manifest)
    assert "token=secret" not in dumped
    assert "user:pass@" not in dumped
    assert signed not in dumped
    signed_row = next(row for row in assets if row["origin"] == "https://img.test")
    assert "source_url" not in signed_row
    assert signed_row["locator_sha256"].startswith("sha256:")
    plain_row = next(row for row in assets if row.get("source_url") == plain)
    assert plain_row["origin"] == "https://img.test"


async def test_provenance_view_uses_exact_inclusions(
    session: AsyncSession, client: httpx.AsyncClient, tmp_path: Path
) -> None:
    owner = await make_user(session)
    edition_id, _ = await publish_edition(session, user_id=owner)
    rows = [
        dict(r)
        for r in (
            await session.execute(
                text(
                    "SELECT ei.item_version_id, v.item_id, i.source_id"
                    " FROM edition_items ei"
                    " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = ei.user_id"
                    " JOIN items i ON i.id = v.item_id AND i.user_id = v.user_id"
                    " WHERE ei.edition_id = :e AND ei.user_id = :u"
                    " ORDER BY ei.rundown_group, ei.position"
                ),
                {"e": edition_id, "u": owner},
            )
        ).mappings()
    ]
    assert rows
    first = rows[0]
    new_version_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO item_versions"
            " (id, user_id, item_id, type, schema_version, title, url, canonical_url,"
            " canonical_url_version, published_at, payload, content_hash,"
            " content_hash_version, revision)"
            " SELECT :new_id, user_id, item_id, type, schema_version, 'Corrected title', url,"
            " canonical_url, canonical_url_version, published_at, payload,"
            " sha256('Corrected title'::bytea), content_hash_version, revision + 1"
            " FROM item_versions WHERE id = :old AND user_id = :u"
        ),
        {"new_id": new_version_id, "old": first["item_version_id"], "u": owner},
    )
    await session.commit()
    await auth(client, session, owner)
    response = await client.get(f"/v1/editions/{edition_id}/provenance")
    assert response.status_code == 200, response.text
    view = response.json()
    manifest = await session.scalar(
        text("SELECT artifact_manifest FROM editions WHERE id = :e AND user_id = :u"),
        {"e": edition_id, "u": owner},
    )
    inclusions = manifest["inclusions"]
    assert [item["item_version_id"] for item in view["items"]] == [
        inclusion["item_version_id"] for inclusion in inclusions
    ]
    assert str(new_version_id) not in {item["item_version_id"] for item in view["items"]}
    for item in view["items"]:
        assert item["links"]["item_version"] is True
        assert item["links"]["item"] is True
        assert item["links"]["source"] is True
        assert item["links"]["source_run"] is False
        assert item["wasGeneratedBy"] == "unknown"
        assert "source_run" in item["unknown"]
    assert view["items"][0]["item_version_id"] == str(first["item_version_id"])
    assert view["items"][0]["source_id"] == str(first["source_id"])
    await erase_account(
        session, user_id=owner, tombstone_path=tmp_path / "erasure-tombstones.jsonl"
    )
    await session.commit()
    remaining = await session.scalar(
        text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": owner}
    )
    assert remaining == 0
    plans = await session.scalar(
        text("SELECT count(*) FROM edition_page_plans WHERE user_id = :u"), {"u": owner}
    )
    assert plans == 0
    erased = await client.get(f"/v1/editions/{edition_id}/provenance")
    assert erased.status_code == 401
    assert erased.json()["code"] in {"auth_error", "session_revoked"}
