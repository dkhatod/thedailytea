"""Stored section publication through the real API and database."""

from __future__ import annotations

import io
import json
import shutil
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.models import Base
from app.services.edition_replay import replay_edition
from app.services.picture_bytes_store import remember_origin
from tests.clock_fakes import FixedClock
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_app import app_client
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 14, 3, 30, tzinfo=UTC)
PICTURE_URL = "https://example.test/section-publication-picture.jpg"
COOKIE = "tdt_session"


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (1200, 750), (30, 90, 160)).save(out, format="PNG")
    return out.getvalue()


def _payload(
    title: str, *, with_picture: bool = False, picture_url: str = PICTURE_URL
) -> dict[str, object]:
    payload: dict[str, object] = {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": (NOW - timedelta(hours=1)).isoformat(),
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same for the winter programme. " * 40},
        ],
    }
    if with_picture:
        payload["image"] = {
            "url": picture_url,
            "width": 1200,
            "height": 750,
            "sharpness": 0.72,
            "contrast": 0.55,
            "focus_x": 0.5,
            "focus_y": 0.45,
            "ink": 0.2,
            "flat": 0.1,
            "edge": 0.35,
            "credit": "Photo: Ana Ruiz",
            "caption": "Harbour at dawn",
        }
    return payload


async def _auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


@pytest.fixture()
async def section_client(
    database: Database, session: AsyncSession
) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database, clock=FixedClock(NOW)) as client:
        yield client
    await session.rollback()


async def _paper_with_item(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    with_item: bool = True,
    with_picture: bool = False,
    section_id: str = "night_out",
    allowed: list[str] | None = None,
) -> uuid.UUID:
    paper_id = await seed_profile(
        session,
        user_id=user_id,
        schedule={
            "schema": 1,
            "days": [1, 2, 3, 4, 5],
            "time": "07:00",
            "timezone": "America/New_York",
        },
    )
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=paper_id, source_id=source_id, alias="alpha"
    )
    if with_item:
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id="section-entry",
            title="Harbour section note",
            url="https://example.test/section-entry",
            published_at=NOW - timedelta(hours=1),
            payload=_payload("Harbour section note", with_picture=with_picture),
        )
    await session.commit()
    await _configure_section(
        session, user_id=user_id, paper_id=paper_id, section_id=section_id, allowed=allowed
    )
    return paper_id


def _config_body(
    body: dict[str, Any], section_id: str, allowed: list[str] | None
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "sections": [
            {key: value for key, value in row.items() if key != "origin"}
            for row in body["sections"]
        ],
        "routes": [
            {"source": r["source"], "section": r["section"], "relation": r["relation"]}
            for r in body["routes"]
        ],
        "graph": body["graph"],
    }
    constraints: dict[str, Any] = {}
    if allowed is not None:
        constraints["allowed_capabilities"] = allowed
    payload["sections"].append(
        {
            "id": section_id,
            "name": section_id.replace("_", " ").title(),
            "parent": None,
            "position": 100,
            "hidden": False,
            "room": "usual",
            "priority": 99,
            "cap": None,
            "fallback": False,
            "intent": {"emphasis": "image_first"},
            "mode": "derived",
            "constraints": constraints,
        }
    )
    style_ids = [row["id"] for row in body["sections"]]
    payload["routes"] = [
        {"source": "alpha", "section": section_id, "relation": "home"},
        *[{"source": "alpha", "section": sid, "relation": "never"} for sid in style_ids],
    ]
    return payload


async def _configure_section(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    section_id: str,
    allowed: list[str] | None,
) -> None:
    from app.curated.contracts.paper_sections import PaperSectionConfig
    from app.services.paper_sections import get_sections, save_sections

    view = await get_sections(session, user_id=user_id, paper_id=paper_id)
    body = {
        "sections": [
            {key: value for key, value in row.model_dump(mode="json").items() if key != "origin"}
            for row in view.config.sections
        ],
        "routes": [
            {"source": r.source, "section": r.section, "relation": r.relation}
            for r in view.config.routes
        ],
        "graph": view.config.graph.model_dump(mode="json"),
    }
    payload = _config_body(body, section_id, allowed)
    await save_sections(
        session,
        user_id=user_id,
        paper_id=paper_id,
        proposed=PaperSectionConfig.model_validate(payload),
    )
    await session.commit()


async def _edition_snapshot(session: AsyncSession, edition_id: uuid.UUID) -> dict[str, object]:
    row = (
        (
            await session.execute(
                text(
                    "SELECT artifact_manifest, composition_plan, style_snapshot, source_snapshot,"
                    " replay_recipe FROM editions WHERE id = :e"
                ),
                {"e": edition_id},
            )
        )
        .mappings()
        .one()
    )
    plans = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan::text AS p FROM edition_page_plans"
                    " WHERE edition_id = :e ORDER BY frame_id"
                ),
                {"e": edition_id},
            )
        )
        .mappings()
        .all()
    )
    wires = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_n, etag, encode(gzip, 'hex') AS g FROM edition_plan_wire"
                    " WHERE edition_id = :e ORDER BY frame_id, page_n"
                ),
                {"e": edition_id},
            )
        )
        .mappings()
        .all()
    )
    return {
        "manifest": row["artifact_manifest"],
        "composition_plan": row["composition_plan"],
        "style": row["style_snapshot"],
        "sources": row["source_snapshot"],
        "recipe": row["replay_recipe"],
        "plans": [dict(p) for p in plans],
        "wires": [dict(w) for w in wires],
    }


async def test_publish_section_appends_manual_edition_with_paper_local_day_and_replays(
    section_client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for target in (
        "app.services.section_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
        "app.services.compose_publication.engine_revision_for_publish",
        "app.services.curated_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda: "rev-test")
    user_id = await make_user(session)
    paper_id = await _paper_with_item(session, user_id=user_id)
    await _auth(section_client, session, user_id)
    from app.services.compose import ComposeService

    editorial_id = await ComposeService(session).compose(paper_id, now=NOW, trigger="manual")
    await session.commit()
    editorial_before = await _edition_snapshot(session, editorial_id)
    before_counts = int(
        await session.scalar(
            text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": user_id}
        )
    )
    response = await section_client.post(
        f"/v1/papers/{paper_id}/sections/night_out/publish",
        headers={"Idempotency-Key": "first-publish"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["paper_id"] == str(paper_id)
    assert body["section_id"] == "night_out"
    assert body["number"] == 2
    assert body["trigger"] == "manual"
    assert body["local_date"] == "2026-11-13"
    assert body["composed_at"] == "2026-11-14T03:30:00Z"
    edition_id = uuid.UUID(body["edition_id"])
    row = (
        (
            await session.execute(
                text(
                    "SELECT id, number, local_date, composed_at, trigger, scheduled_slot,"
                    " composition_plan, plan_schema_version, replay_recipe, composition_version"
                    " FROM editions WHERE id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": user_id},
            )
        )
        .mappings()
        .one()
    )
    assert row["number"] == 2
    assert str(row["local_date"]) == "2026-11-13"
    assert row["trigger"] == "manual" and row["scheduled_slot"] is None
    assert row["plan_schema_version"] == 16
    assert row["composition_version"] == "curated/16"
    assert "editorial" not in row["composition_plan"]
    record = row["composition_plan"]["section"]
    assert record["section_id"] == "night_out"
    assert record["schema_version"] == "16"
    recipe = cast("dict[str, Any]", row["replay_recipe"])
    assert recipe["section"]["input"]["id"] == "night_out"
    assert recipe["section"]["offers"][0]["item_version_id"]
    assert recipe["recipe_digest"].startswith("sha256:")
    assert "https://example.test/section-entry" not in json.dumps(recipe)
    assert len(Base.tables) == 43
    plans = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan FROM edition_page_plans"
                    " WHERE edition_id = :e ORDER BY frame_id"
                ),
                {"e": edition_id},
            )
        )
        .mappings()
        .all()
    )
    assert [p["frame_id"] for p in plans] == ["a4", "phone"]
    for plan in plans:
        assert plan["page_plan"]["edition_id"] == str(edition_id)
        assert plan["page_plan"]["schema_version"] == "16"
    items = (
        (
            await session.execute(
                text(
                    "SELECT rundown_group, item_version_id FROM edition_items"
                    " WHERE edition_id = :e ORDER BY position"
                ),
                {"e": edition_id},
            )
        )
        .mappings()
        .all()
    )
    assert items and items[0]["rundown_group"] == "night_out"
    listing = await section_client.get(f"/v1/papers/{paper_id}/editions")
    assert listing.status_code == 200
    assert any(item["id"] == str(edition_id) for item in listing.json()["items"])
    detail = await section_client.get(f"/v1/editions/{edition_id}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["number"] == 2
    render = await section_client.get(f"/v1/editions/{edition_id}/replay?level=render")
    assert render.status_code == 200, render.text
    assert render.json()["status"] == "match"
    recipe_response = await section_client.get(f"/v1/editions/{edition_id}/replay?level=recipe")
    assert recipe_response.status_code == 200, recipe_response.text
    assert recipe_response.json()["status"] == "match", recipe_response.json()
    assert recipe_response.json()["complete"] is True
    snapshot_before = await _edition_snapshot(session, edition_id)
    import socket

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("section replay must not open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    receipt = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match" and receipt.complete is True
    assert await _edition_snapshot(session, edition_id) == snapshot_before
    replay = await section_client.post(
        f"/v1/papers/{paper_id}/sections/night_out/publish",
        headers={"Idempotency-Key": "first-publish"},
    )
    assert replay.status_code == 200, replay.text
    assert replay.json() == body
    assert (
        int(
            await session.scalar(
                text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": user_id}
            )
        )
        == before_counts + 1
    )
    assert await _edition_snapshot(session, editorial_id) == editorial_before
    mismatch = await section_client.post(
        f"/v1/papers/{paper_id}/sections/record_room/publish",
        headers={"Idempotency-Key": "first-publish"},
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["code"] == "idempotency_key_mismatch"


async def test_publish_section_refuses_foreign_csrf_missing_material_and_bad_pack(
    section_client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await make_user(session)
    other_id = await make_user(session)
    paper_id = await _paper_with_item(session, user_id=user_id)
    empty_paper = await _paper_with_item(session, user_id=user_id, with_item=False)
    await _auth(section_client, session, user_id)
    foreign = await section_client.post(f"/v1/papers/{empty_paper}/sections/night_out/publish")
    assert foreign.status_code == 409
    assert foreign.json()["code"] == "section_material_unavailable"
    unknown = await section_client.post(f"/v1/papers/{paper_id}/sections/missing/publish")
    assert unknown.status_code == 404
    csrf = await section_client.post(
        f"/v1/papers/{paper_id}/sections/night_out/publish",
        headers={"Origin": "https://evil.test"},
    )
    assert csrf.status_code == 403, csrf.text
    assert csrf.json()["code"] == "origin_mismatch"
    bad_key = await section_client.post(
        f"/v1/papers/{paper_id}/sections/night_out/publish",
        headers={"Idempotency-Key": "bad key"},
    )
    assert bad_key.status_code == 422
    no_pack = await section_client.post(f"/v1/papers/{paper_id}/sections/news/publish")
    assert no_pack.status_code == 409
    assert no_pack.json()["code"] == "section_unavailable"
    assert (
        int(
            await session.scalar(
                text("SELECT count(*) FROM editions WHERE user_id = :u"), {"u": user_id}
            )
        )
        == 0
    )
    other_paper = await _paper_with_item(session, user_id=other_id)
    section_client.cookies.clear()
    await _auth(section_client, session, other_id)
    foreign_paper = await section_client.post(f"/v1/papers/{paper_id}/sections/night_out/publish")
    assert foreign_paper.status_code == 404
    own_other = await section_client.post(f"/v1/papers/{other_paper}/sections/night_out/publish")
    assert own_other.status_code == 201, own_other.text


async def test_section_picture_bindings_replay_match_and_tamper_diverges(
    section_client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    monkeypatch.setattr(
        "app.services.section_publication.engine_revision_for_publish", lambda: "rev-test"
    )
    monkeypatch.setattr(
        "app.services.edition_replay_recipe.engine_revision_for_publish", lambda: "rev-test"
    )
    remember_origin(PICTURE_URL, _png())
    user_id = await make_user(session)
    paper_id = await _paper_with_item(
        session, user_id=user_id, with_picture=True, allowed=["picture"]
    )
    await _auth(section_client, session, user_id)
    response = await section_client.post(f"/v1/papers/{paper_id}/sections/night_out/publish")
    assert response.status_code == 201, response.text
    edition_id = uuid.UUID(response.json()["edition_id"])
    recipe = cast(
        "dict[str, Any]",
        await session.scalar(
            text("SELECT replay_recipe FROM editions WHERE id = :e"), {"e": edition_id}
        ),
    )
    bindings = recipe["rendition_bindings"]
    assert bindings and bindings[0]["state"] == "stored"
    receipt = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match", receipt
    plan = (
        (
            await session.execute(
                text(
                    "SELECT page_plan FROM edition_page_plans"
                    " WHERE edition_id = :e AND frame_id = 'a4'"
                ),
                {"e": edition_id},
            )
        )
        .mappings()
        .one()["page_plan"]
    )
    plan["pages"][0]["primitives"] = [
        {**node, "picture_rendition": {**node["picture_rendition"], "stored_px": [1, 1]}}
        if node.get("type") == "picture"
        else node
        for node in plan["pages"][0]["primitives"]
    ]
    await session.execute(
        text(
            "DELETE FROM edition_page_plans"
            " WHERE edition_id = :e AND user_id = :u AND frame_id = 'a4'"
        ),
        {"e": edition_id, "u": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
            " VALUES (:e, :u, 'a4', CAST(:p AS jsonb))"
        ),
        {"p": json.dumps(plan), "e": edition_id, "u": user_id},
    )
    await session.commit()
    tampered = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert tampered is not None and tampered.status == "diverged"
    assert any(reason.code == "plan_differs" for reason in tampered.reasons)
    await session.execute(
        text("DELETE FROM edition_pictures WHERE edition_id = :e AND user_id = :u"),
        {"e": edition_id, "u": user_id},
    )
    await session.commit()
    missing = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert missing is not None and missing.status == "unavailable"
    assert any(reason.code == "rendition_missing" for reason in missing.reasons)


async def test_section_pack_data_change_diverges_while_stored_edition_stays(
    section_client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        "app.services.section_publication.engine_revision_for_publish", lambda: "rev-test"
    )
    monkeypatch.setattr(
        "app.services.edition_replay_recipe.engine_revision_for_publish", lambda: "rev-test"
    )
    user_id = await make_user(session)
    paper_id = await _paper_with_item(session, user_id=user_id)
    await _auth(section_client, session, user_id)
    response = await section_client.post(f"/v1/papers/{paper_id}/sections/night_out/publish")
    assert response.status_code == 201, response.text
    edition_id = uuid.UUID(response.json()["edition_id"])
    before = await _edition_snapshot(session, edition_id)
    from app.curated.style_packs import PACKS

    clone_root = tmp_path / "packs"
    clone_root.mkdir()
    shutil.copytree(PACKS / "night_out", clone_root / "night_out")
    contract_path = clone_root / "night_out" / "section.json"
    contract = json.loads(contract_path.read_text())
    contract["layout"]["gap_px"] = 7
    contract_path.write_text(json.dumps(contract, indent=2) + "\n")
    monkeypatch.setattr("app.services.section_replay_recipe.PACKS", clone_root)
    receipt = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "diverged"
    codes = {str(reason.code) for reason in receipt.reasons}
    assert "contract_digest_differs" in codes
    assert await _edition_snapshot(session, edition_id) == before
