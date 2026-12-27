"""R1 thin replay shell on disposable Postgres: column, freeze, receipts, scope."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.models import Base
from app.repositories.edition_writes import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.services import account_export
from app.services.compose import ComposeService
from app.services.compose_publication import with_artifacts
from app.services.edition_pictures import bind_edition_pictures
from app.services.edition_publish import write_edition
from app.services.edition_replay import replay_edition
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
COOKIE = "tdt_session"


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


async def paper(
    session: AsyncSession, *, user_id: uuid.UUID, items: int = 3
) -> tuple[uuid.UUID, uuid.UUID]:
    profile_id = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
    )
    await link_source(
        session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias="alpha"
    )
    versions = []
    for index in range(items):
        title = f"Harbour note {index + 1}"
        _item, version = await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=payload(title),
        )
        versions.append(version)
    await session.flush()
    return profile_id, versions[0]


async def auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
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


async def publish(
    session: AsyncSession,
    profile_id: uuid.UUID,
    monkeypatch: pytest.MonkeyPatch,
    *,
    revision: str | None = "rev-test",
) -> uuid.UUID:
    for target in (
        "app.services.curated_recipe.engine_revision_for_publish",
        "app.services.compose_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda _revision=revision: _revision)
    return await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")


async def snapshot(session: AsyncSession, edition_id: uuid.UUID) -> dict[str, object]:
    row = (
        (
            await session.execute(
                text(
                    "SELECT artifact_manifest, style_snapshot, source_snapshot, replay_recipe"
                    " FROM editions WHERE id = :e"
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
    count_queries = {
        "editions": "SELECT count(*) FROM editions",
        "edition_page_plans": "SELECT count(*) FROM edition_page_plans",
        "edition_plan_wire": "SELECT count(*) FROM edition_plan_wire",
        "edition_items": "SELECT count(*) FROM edition_items",
        "edition_cuts": "SELECT count(*) FROM edition_cuts",
        "edition_pictures": "SELECT count(*) FROM edition_pictures",
        "jobs": "SELECT count(*) FROM jobs",
    }
    counts = {
        table: int(await session.scalar(text(query))) for table, query in count_queries.items()
    }
    return {
        "manifest": row["artifact_manifest"],
        "style": row["style_snapshot"],
        "sources": row["source_snapshot"],
        "recipe": row["replay_recipe"],
        "plans": [dict(p) for p in plans],
        "wires": [dict(w) for w in wires],
        "counts": counts,
    }


async def clone_edition(
    session: AsyncSession,
    *,
    source_id: uuid.UUID,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int,
    recipe_mutation=None,
    plan_mutation=None,
    wire_mutation=None,
    resign: bool = True,
    plan_schema_version: int | None = None,
    renderer_version: str | None = None,
) -> uuid.UUID:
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
    recipe = json.loads(json.dumps(source["replay_recipe"])) if source["replay_recipe"] else None
    if recipe is not None:
        recipe["edition_identity"]["edition_id"] = str(new_id)
        recipe["edition_identity"]["number"] = number
        if recipe_mutation is not None:
            recipe_mutation(recipe)
        if resign and recipe.get("recipe_digest"):
            from app.curated.contracts.edition_replay import recipe_digest

            body = {k: v for k, v in recipe.items() if k != "recipe_digest"}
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
            "psv": plan_schema_version
            if plan_schema_version is not None
            else source["plan_schema_version"],
            "rv": renderer_version if renderer_version is not None else source["renderer_version"],
            "manifest": json.dumps(manifest),
            "cwc": source["cut_window_count"],
            "csc": source["cut_seen_count"],
            "pc": source["page_count"],
            "notes": json.dumps(source["notes"]) if source["notes"] is not None else None,
            "recipe": json.dumps(recipe) if recipe is not None else None,
        },
    )
    plans = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan FROM edition_page_plans"
                    " WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": source_id, "u": user_id},
            )
        )
        .mappings()
        .all()
    )
    for plan in plans:
        document = json.loads(json.dumps(plan["page_plan"]))
        if plan_mutation is not None:
            document = plan_mutation(plan["frame_id"], document)
        await session.execute(
            text(
                "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
                " VALUES (:e, :u, :f, CAST(:p AS jsonb))"
            ),
            {"e": new_id, "u": user_id, "f": plan["frame_id"], "p": json.dumps(document)},
        )
    wires = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                    " WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": source_id, "u": user_id},
            )
        )
        .mappings()
        .all()
    )
    for wire in wires:
        body = bytes(wire["gzip"])
        etag = wire["etag"]
        if wire_mutation is not None:
            body, etag = wire_mutation(wire["frame_id"], wire["page_n"], body, etag)
        await session.execute(
            text(
                "INSERT INTO edition_plan_wire (edition_id, user_id, frame_id, page_n, gzip, etag)"
                " VALUES (:e, :u, :f, :n, CAST(:g AS bytea), :etag)"
            ),
            {
                "e": new_id,
                "u": user_id,
                "f": wire["frame_id"],
                "n": wire["page_n"],
                "g": body,
                "etag": etag,
            },
        )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons)"
            " SELECT :new, user_id, rundown_group, position, item_version_id, reasons"
            " FROM edition_items WHERE edition_id = :source AND user_id = :u"
        ),
        {"new": new_id, "source": source_id, "u": user_id},
    )
    await session.commit()
    return new_id


async def test_replay_column_is_nullable_jsonb_and_append_guarded(
    session: AsyncSession,
) -> None:
    assert len(Base.tables) == 43
    row = (
        (
            await session.execute(
                text(
                    "SELECT data_type, is_nullable FROM information_schema.columns"
                    " WHERE table_name = 'editions' AND column_name = 'replay_recipe'"
                )
            )
        )
        .mappings()
        .one()
    )
    assert row["data_type"] == "jsonb" and row["is_nullable"] == "YES"
    check = await session.scalar(
        text(
            "SELECT count(*) FROM pg_constraint"
            " WHERE conrelid = 'editions'::regclass AND conname = 'editions_replay_recipe_check'"
        )
    )
    assert check == 1
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, pytest.MonkeyPatch())
    await session.commit()
    with pytest.raises(DBAPIError):
        async with session.begin_nested():
            await session.execute(
                text("UPDATE editions SET replay_recipe = '{}'::jsonb WHERE id = :e"),
                {"e": edition_id},
            )


async def test_publication_freezes_recipe_and_route_render_and_recipe_match(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=2)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    before = await snapshot(session, edition_id)
    recipe = before["recipe"]
    assert isinstance(recipe, dict)
    assert recipe["recipe_version"] == 1
    assert recipe["recipe_digest"].startswith("sha256:")
    assert recipe["identity"]["composition_kind"] == "editorial"
    assert recipe["identity"]["engine"]["engine_revision"] == "rev-test"
    dumped = json.dumps(recipe)
    assert "Harbour note" not in dumped
    assert "Tickets stay the same" not in dumped
    await auth(client, session, user)

    render = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert render.status_code == 200, render.text
    render_body = render.json()
    assert render_body["level"] == "render"
    assert render_body["status"] == "match" and render_body["complete"] is True
    assert render_body["recipe_recorded"] is True
    assert render_body["identity_digest"] == recipe["identity"]["identity_digest"]
    assert render_body["scope"] == {
        "selection_ran": False,
        "ranking_ran": False,
        "layout_ran": "none",
    }
    names = [check["name"] for check in render_body["checks"]]
    assert names[0] == "recipe" and names[-1] == "shipped"
    assert render.headers.get("etag")
    again = await client.get(
        f"/v1/editions/{edition_id}/replay",
        params={"level": "render"},
        headers={"If-None-Match": render.headers["etag"]},
    )
    assert again.status_code == 304

    answer = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "recipe"})
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["level"] == "recipe"
    assert body["status"] == "match", body
    assert body["complete"] is True
    assert body["scope"] == {
        "selection_ran": True,
        "ranking_ran": True,
        "layout_ran": "replay",
    }
    assert body["identity_digest"] == recipe["identity"]["identity_digest"]
    states = {check["name"]: check["state"] for check in body["checks"]}
    assert states["recipe"] == states["recipe_digest"] == states["plan"] == "pass"
    assert states["wire"] == states["manifest"] == "pass"
    assert states["sections"] == "skipped"
    assert "no-store" in answer.headers["cache-control"]
    assert "scope_editorial_only" in {reason["code"] for reason in body["reasons"]}

    after = await snapshot(session, edition_id)
    assert after == before


async def test_old_null_recipe_renders_match_and_recipe_is_unrecorded(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    for target in (
        "app.services.curated_recipe.engine_revision_for_publish",
        "app.services.compose_publication.engine_revision_for_publish",
        "app.services.edition_replay_recipe.engine_revision_for_publish",
    ):
        monkeypatch.setattr(target, lambda: "rev-test")
    composed = await ComposeService(session).plan(profile_id, now=NOW, trigger="manual")
    composed = await bind_edition_pictures(composed)
    composed = with_artifacts(composed)
    await write_edition(
        EditionWriteRepo(session),
        composed,
        page_plans=EditionPagePlanRepo(session, user_id=user),
    )
    edition_id = composed.edition_id
    await session.commit()
    [stored] = (
        (
            await session.execute(
                text("SELECT replay_recipe FROM editions WHERE id = :e"), {"e": edition_id}
            )
        )
        .mappings()
        .all()
    )
    assert stored["replay_recipe"] is None
    await auth(client, session, user)
    render = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert render.status_code == 200, render.text
    assert render.json()["status"] == "match"
    assert render.json()["recipe_recorded"] is False
    assert "recipe_unrecorded" in {reason["code"] for reason in render.json()["reasons"]}
    recipe = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "recipe"})
    assert recipe.status_code == 200, recipe.text
    body = recipe.json()
    assert body["status"] == "unavailable" and body["complete"] is False
    assert body["recipe_recorded"] is False
    assert "recipe_unrecorded" in {reason["code"] for reason in body["reasons"]}


async def test_foreign_unknown_and_invalid_level_answers(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    profile_id, _ = await paper(session, user_id=owner, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    await auth(client, session, stranger)
    assert (
        await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    ).status_code == 404
    assert (
        await client.get(f"/v1/editions/{uuid.uuid4()}/replay", params={"level": "recipe"})
    ).status_code == 404
    await auth(client, session, owner)
    invalid = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "other"})
    assert invalid.status_code == 422


async def test_engine_revision_unrecorded_and_tampered_recipe_fail_closed(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch, revision=None)
    await session.commit()
    await auth(client, session, user)
    render = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert render.status_code == 200 and render.json()["status"] == "match"
    recipe = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "recipe"})
    assert recipe.status_code == 200
    assert recipe.json()["status"] == "unavailable"
    assert "engine_revision_unrecorded" in {reason["code"] for reason in recipe.json()["reasons"]}

    good_profile, _ = await paper(session, user_id=user, items=1)
    good = await publish(session, good_profile, monkeypatch, revision="rev-test")
    await session.commit()
    bad = await clone_edition(
        session,
        source_id=good,
        user_id=user,
        paper_id=good_profile,
        number=2,
        recipe_mutation=lambda doc: doc["identity"]["style"].update(
            {"merged_style_digest": "sha256:" + "0" * 64}
        ),
    )
    tampered = await clone_edition(
        session,
        source_id=good,
        user_id=user,
        paper_id=good_profile,
        number=3,
        recipe_mutation=lambda doc: doc.update({"recipe_digest": "sha256:" + "0" * 64}),
        resign=False,
    )
    for edition in (bad, tampered):
        response = await client.get(f"/v1/editions/{edition}/replay", params={"level": "recipe"})
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "unavailable"
        codes = {reason["code"] for reason in response.json()["reasons"]}
        assert codes & {"recipe_digest_mismatch", "recipe_invalid", "identity_digest_differs"}


async def test_tampered_plan_and_wire_return_200_diverged_receipts(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    bad_plan = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=2,
        plan_mutation=lambda frame, doc: {**doc, "pages": []},
    )
    bad_wire = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=3,
        wire_mutation=lambda frame, page_n, body, etag: (body, '"' + "0" * 64 + '"'),
    )
    await auth(client, session, user)
    for edition, expected in ((bad_plan, "plan_differs"), (bad_wire, "wire_differs")):
        response = await client.get(f"/v1/editions/{edition}/replay", params={"level": "render"})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "diverged"
        assert expected in {reason["code"] for reason in body["reasons"]}


async def test_missing_referenced_material_reports_unavailable_without_network(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    ghost = str(uuid.uuid4())

    def drop_material(doc: dict) -> None:
        doc["editorial"]["pool"][0]["item_version_id"] = ghost
        doc["editorial"]["pool"][0]["item_id"] = ghost

    missing = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=2,
        recipe_mutation=drop_material,
    )
    await auth(client, session, user)
    response = await client.get(f"/v1/editions/{missing}/replay", params={"level": "recipe"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "unavailable"
    assert "input_version_missing" in {reason["code"] for reason in body["reasons"]}


async def test_account_export_includes_replay_recipe(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    exported = await account_export.export_account(session, user_id=user)
    [row] = [e for e in exported["packet"]["editions"] if e["id"] == edition_id]
    assert row["replay_recipe"]["recipe_version"] == 1


async def test_replay_service_is_read_only_and_needs_no_network(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket

    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    before = await snapshot(session, edition_id)

    def refuse(*args, **kwargs):
        raise AssertionError("replay must never open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match"
    await session.rollback()
    after = await snapshot(session, edition_id)
    assert after == before


@pytest.mark.parametrize("digest", [b"h", b"\x01" * 31, b"\x01" * 33])
async def test_item_versions_content_hash_is_a_32_byte_digest(
    session: AsyncSession, digest: bytes
) -> None:
    user = await make_user(session)
    source_id = await seed_source(session, user_id=user, alias="alpha")
    item_id, _ = await seed_item(
        session,
        user_id=user,
        source_id=source_id,
        external_id="hash-length",
        title="Hash length",
        url="https://example.test/hash-length",
        published_at=NOW,
    )
    with pytest.raises(DBAPIError, match="item_versions_content_hash_length_check"):
        await session.execute(
            text(
                "INSERT INTO item_versions (user_id, item_id, type, schema_version, payload,"
                " content_hash, content_hash_version, revision)"
                " VALUES (:u, :i, 'article', 1, '{}'::jsonb, :h, 1, 2)"
            ),
            {"u": user, "i": item_id, "h": digest},
        )
