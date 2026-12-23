"""Reopen, typed failure, provenance and erasure tests for artifact_manifest v1."""

from __future__ import annotations

import json
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import artifact_contract
from app.services.account_erase import erase_account
from tests.edition_manifest_fixtures import (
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
        renderer_version="page-plan/13",
        plan_schema_version=13,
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
        renderer_version="page-plan/12",
        plan_schema_version=12,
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
    session: AsyncSession, client: httpx.AsyncClient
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
            " CAST('corrected' AS bytea), content_hash_version, revision + 1"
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
    await erase_account(session, user_id=owner)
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
