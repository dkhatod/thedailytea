"""Section recipe replay edge witnesses: missing rows, missing pictures and tampering."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.composition_identity import CompositionIdentity, identity_body_digest
from app.db import Database
from app.services.edition_replay import replay_edition
from app.services.picture_bytes_store import PictureBytesStore, remember_origin
from tests.clock_fakes import FixedClock
from tests.fixtures_app import app_client
from tests.support import make_user
from tests.test_section_publication_db import (
    NOW,
    PICTURE_URL,
    _auth,
    _edition_snapshot,
    _paper_with_item,
    _png,
)

pytestmark = pytest.mark.slow


@pytest.fixture()
async def section_client(
    database: Database, session: AsyncSession
) -> AsyncIterator[httpx.AsyncClient]:
    async with app_client(database, clock=FixedClock(NOW)) as client:
        yield client
    await session.rollback()


async def _clone_edition(
    session: AsyncSession,
    *,
    source_id: uuid.UUID,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int,
    recipe_mutation=None,
    resign: bool = True,
) -> uuid.UUID:
    from app.curated.contracts.edition_replay import recipe_digest
    from app.services.artifact_contract import compute_manifest_digest

    source = (
        (
            await session.execute(
                text("SELECT * FROM editions WHERE id = :e AND user_id = :u"),
                {"e": source_id, "u": user_id},
            )
        )
        .mappings()
        .one()
    )
    new_id = uuid.uuid4()
    manifest = json.loads(json.dumps(source["artifact_manifest"]))
    manifest["edition"]["id"] = str(new_id)
    manifest["edition"]["number"] = number
    manifest["manifest_digest"] = compute_manifest_digest(manifest)
    recipe = json.loads(json.dumps(source["replay_recipe"]))
    recipe["edition_identity"]["edition_id"] = str(new_id)
    recipe["edition_identity"]["number"] = number
    if recipe_mutation is not None:
        recipe_mutation(recipe)
    if resign:
        body = {key: value for key, value in recipe.items() if key != "recipe_digest"}
        recipe["recipe_digest"] = recipe_digest(body)
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, scheduled_slot, style_snapshot, source_snapshot, composition_plan,"
            " composition_version, plan_schema_version, renderer_version, artifact_manifest,"
            " cut_window_count, cut_seen_count, page_count, notes, replay_recipe)"
            " VALUES (:id, :paper_id, :u, :number, :local_date, :composed_at, :trigger,"
            " :scheduled_slot, CAST(:style AS jsonb), CAST(:sources AS jsonb),"
            " CAST(:composition AS jsonb), :cv, :psv, :rv, CAST(:manifest AS jsonb),"
            " :cwc, :csc, :pc, CAST(:notes AS jsonb), CAST(:recipe AS jsonb))"
        ),
        {
            "id": new_id,
            "paper_id": paper_id,
            "u": user_id,
            "number": number,
            "local_date": source["local_date"],
            "composed_at": source["composed_at"],
            "trigger": source["trigger"],
            "scheduled_slot": source["scheduled_slot"],
            "style": json.dumps(source["style_snapshot"]),
            "sources": json.dumps(source["source_snapshot"]),
            "composition": json.dumps(source["composition_plan"]),
            "cv": source["composition_version"],
            "psv": source["plan_schema_version"],
            "rv": source["renderer_version"],
            "manifest": json.dumps(manifest),
            "cwc": source["cut_window_count"],
            "csc": source["cut_seen_count"],
            "pc": source["page_count"],
            "notes": json.dumps(source["notes"]) if source["notes"] is not None else None,
            "recipe": json.dumps(recipe),
        },
    )
    await session.commit()
    return new_id


async def test_missing_stored_material_version_is_typed_unavailable_in_replay(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    for target in (
        "app.services.section_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda: "rev-test")
    user_id = await make_user(session)
    paper_id = await _paper_with_item(session, user_id=user_id)
    import socket

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("section publication and replay must not open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    from app.services.section_publication import publish_section

    outcome = await publish_section(
        session,
        user_id=user_id,
        paper_id=paper_id,
        section_id="night_out",
        now=NOW,
    )
    await session.commit()
    edition_id = uuid.UUID(str(outcome.body["edition_id"]))
    missing_id = str(uuid.uuid4())

    def mutate(recipe: dict[str, Any]) -> None:
        recipe["section"]["offers"][0]["item_version_id"] = missing_id

    clone = await _clone_edition(
        session,
        source_id=edition_id,
        user_id=user_id,
        paper_id=paper_id,
        number=2,
        recipe_mutation=mutate,
    )
    receipt = await replay_edition(session, user_id=user_id, edition_id=clone, level="recipe")
    assert receipt is not None and receipt.status == "unavailable" and receipt.complete is False
    reason = next(one for one in receipt.reasons if one.code == "input_version_missing")
    assert reason.params == {"item_version_id": missing_id}
    bad = await _clone_edition(
        session,
        source_id=edition_id,
        user_id=user_id,
        paper_id=paper_id,
        number=3,
        recipe_mutation=mutate,
        resign=False,
    )
    tampered = await replay_edition(session, user_id=user_id, edition_id=bad, level="recipe")
    assert tampered is not None and tampered.status == "unavailable"
    assert any(one.code == "recipe_digest_mismatch" for one in tampered.reasons)


async def test_missing_only_picture_bindings_match_and_row_tamper_diverges(
    section_client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    for target in (
        "app.services.section_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda: "rev-test")
    remember_origin(PICTURE_URL, _png())
    PictureBytesStore.at().path(PICTURE_URL).unlink()
    user_id = await make_user(session)
    paper_id = await _paper_with_item(
        session, user_id=user_id, with_picture=True, allowed=["picture"]
    )
    await _auth(section_client, session, user_id)
    response = await section_client.post(f"/v1/papers/{paper_id}/sections/night_out/publish")
    assert response.status_code == 201, response.text
    edition_id = uuid.UUID(response.json()["edition_id"])
    assert (
        await session.scalar(
            text("SELECT count(*) FROM edition_pictures WHERE edition_id = :e AND user_id = :u"),
            {"e": edition_id, "u": user_id},
        )
        == 0
    )
    recipe = cast(
        "dict[str, Any]",
        await session.scalar(
            text("SELECT replay_recipe FROM editions WHERE id = :e"), {"e": edition_id}
        ),
    )
    bindings = recipe["rendition_bindings"]
    assert bindings[0]["state"] == "missing"
    assert bindings[0]["cause"] == "source_unavailable"
    assert recipe["identity"]["materials"]["renditions"] is None
    receipt = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match" and receipt.complete is True
    assert all(
        check.state == "pass"
        for check in receipt.checks
        if check.name in ("plan", "wire", "manifest", "materials")
    )


async def test_section_recipe_replay_fails_closed_when_frozen_picture_facts_differ(
    section_client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    for target in (
        "app.services.section_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda: "rev-test")
    remember_origin(PICTURE_URL, _png())
    PictureBytesStore.at().path(PICTURE_URL).unlink()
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
    assert recipe["identity"]["materials"]["picture_facts"]

    def mutate(cloned: dict[str, Any]) -> None:
        facts = cloned["identity"]["materials"]["picture_facts"]
        facts[0]["content_digest"] = "0" * 64
        facts[0]["facts_digest"] = "sha256:" + "1" * 64
        identity = CompositionIdentity.model_validate(cloned["identity"])
        cloned["identity"]["identity_digest"] = identity_body_digest(identity)

    clone = await _clone_edition(
        session,
        source_id=edition_id,
        user_id=user_id,
        paper_id=paper_id,
        number=2,
        recipe_mutation=mutate,
    )
    receipt = await replay_edition(session, user_id=user_id, edition_id=clone, level="recipe")
    assert receipt is not None
    assert receipt.status == "unavailable"
    assert receipt.complete is False
    assert receipt.scope.layout_ran == "none"
    assert "picture_facts_differs" in {one.code for one in receipt.reasons}
    assert next(one for one in receipt.checks if one.name == "picture_facts").state == "fail"


async def test_picture_row_metadata_tamper_diverges_with_field_reason(
    section_client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    for target in (
        "app.services.section_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda: "rev-test")
    remember_origin(PICTURE_URL, _png())
    user_id = await make_user(session)
    paper_id = await _paper_with_item(
        session, user_id=user_id, with_picture=True, allowed=["picture"]
    )
    await _auth(section_client, session, user_id)
    response = await section_client.post(f"/v1/papers/{paper_id}/sections/night_out/publish")
    assert response.status_code == 201, response.text
    edition_id = uuid.UUID(response.json()["edition_id"])
    before = await _edition_snapshot(session, edition_id)
    import socket

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("section replay must not open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    receipt = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match"
    assert await _edition_snapshot(session, edition_id) == before
    row = (
        (
            await session.execute(
                text(
                    "SELECT digest, source_digest, input_digest, transform, source_transform,"
                    " source_url, credit, media_type, width_px, height_px, bytes"
                    " FROM edition_pictures WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": user_id},
            )
        )
        .mappings()
        .one()
    )
    values = {str(key): value for key, value in row.items()}
    values["source_digest"] = "0" * 64
    await session.execute(
        text("DELETE FROM edition_pictures WHERE edition_id = :e AND user_id = :u"),
        {"e": edition_id, "u": user_id},
    )
    await session.execute(
        text(
            "INSERT INTO edition_pictures (edition_id, user_id, digest, source_digest,"
            " input_digest, transform, source_transform, source_url, credit, media_type,"
            " width_px, height_px, bytes)"
            " VALUES (:e, :u, :digest, :source_digest, :input_digest, :transform,"
            " :source_transform, :source_url, :credit, :media_type, :width_px, :height_px,"
            " CAST(:bytes AS bytea))"
        ),
        {"e": edition_id, "u": user_id, **values},
    )
    await session.commit()
    tampered = await replay_edition(session, user_id=user_id, edition_id=edition_id, level="recipe")
    assert tampered is not None and tampered.status == "diverged"
    assert any(
        one.code == "rendition_digest_differs" and one.params.get("field") == "source_digest"
        for one in tampered.reasons
    )
