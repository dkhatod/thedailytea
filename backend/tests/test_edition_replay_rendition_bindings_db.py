"""Recipe-owned rendition bindings: publication freezes them and replay reproduces them."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import uuid
from collections.abc import Iterator, Mapping
from typing import Any, cast

import httpx
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.composition_identity import ReplayReceipt, identity_body_digest
from app.curated.contracts.edition_replay import ReplayRecipe, recipe_digest
from app.models import Base
from app.services.account_export import export_account
from app.services.edition_replay import replay_edition
from app.services.picture_bytes_store import PictureBytesStore, remember_origin
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user
from tests.test_edition_replay_db import NOW, auth, clone_edition, paper, publish, snapshot

pytestmark = pytest.mark.slow

URL = "https://example.test/replay-binding-picture.jpg"


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (1200, 750), (30, 90, 160)).save(out, format="PNG")
    return out.getvalue()


def _address() -> str:
    return hashlib.sha256(URL.encode("utf-8")).hexdigest()


def _codes(receipt: ReplayReceipt) -> set[str]:
    return {str(reason.code) for reason in receipt.reasons}


def _states(receipt: ReplayReceipt) -> dict[str, str]:
    return {check.name: check.state for check in receipt.checks}


def _picture_nodes(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if node.get("type") == "picture" and node.get("src") == URL:
            yield cast("dict[str, Any]", node)
        for value in node.values():
            yield from _picture_nodes(value)
    elif isinstance(node, list):
        for value in node:
            yield from _picture_nodes(value)


async def _picture_paper(session: AsyncSession, *, user_id: uuid.UUID) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id)
    source = await seed_source(session, user_id=user_id, alias="alpha")
    source_beta = await seed_source(session, user_id=user_id, alias="beta")
    source_gamma = await seed_source(session, user_id=user_id, alias="gamma")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'rss' WHERE id = ANY(CAST(:ids AS uuid[]))"),
        {"ids": [source, source_beta, source_gamma]},
    )
    await link_source(session, user_id=user_id, profile_id=profile, source_id=source, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_beta, alias="beta"
    )
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_gamma, alias="gamma"
    )
    payload: dict[str, object] = {
        "title": "Harbour picture note",
        "summary": "the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": NOW.isoformat(),
        "body": [
            {"kind": "paragraph", "text": "Harbour picture note: the board met."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 250},
        ],
        "image": {
            "url": URL,
            "width": 1200,
            "height": 750,
            "sharpness": 0.72,
            "contrast": 0.55,
            "focus_x": 0.5,
            "focus_y": 0.45,
            "ink": 0.2,
            "flat": 0.1,
            "edge": 0.35,
        },
    }
    await seed_item(
        session,
        user_id=user_id,
        source_id=source,
        external_id="picture-entry",
        title="Harbour picture note",
        url="https://example.test/entry-picture",
        published_at=NOW,
        payload=payload,
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_beta,
        external_id="entry-plain",
        title="Harbour plain note",
        url="https://example.test/entry-plain",
        published_at=NOW,
        payload={
            "title": "Harbour plain note",
            "summary": "the harbour board met again.",
            "author": "Ana Ruiz",
            "published_at": NOW.isoformat(),
            "image": {
                "url": URL,
                "width": 1200,
                "height": 750,
                "sharpness": 0.72,
                "contrast": 0.55,
                "focus_x": 0.5,
                "focus_y": 0.45,
                "ink": 0.2,
                "flat": 0.1,
                "edge": 0.35,
            },
            "body": [
                {"kind": "paragraph", "text": "Harbour plain note: the board met again."},
                {"kind": "paragraph", "text": "Tickets stay the same. " * 250},
            ],
        },
    )
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_gamma,
        external_id="entry-third",
        title="Harbour third note",
        url="https://example.test/entry-third",
        published_at=NOW,
        payload={
            "title": "Harbour third note",
            "summary": "the harbour board met once more.",
            "author": "Ana Ruiz",
            "published_at": NOW.isoformat(),
            "image": {
                "url": URL,
                "width": 1200,
                "height": 750,
                "sharpness": 0.72,
                "contrast": 0.55,
                "focus_x": 0.5,
                "focus_y": 0.45,
                "ink": 0.2,
                "flat": 0.1,
                "edge": 0.35,
            },
            "body": [
                {"kind": "paragraph", "text": "Harbour third note: the board met once more."},
                {"kind": "paragraph", "text": "Tickets stay the same. " * 250},
            ],
        },
    )
    await session.flush()
    return profile


@pytest.fixture(autouse=True)
def _picture_stores(tmp_path, monkeypatch):
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    monkeypatch.setenv("PICTURE_CACHE_DIR", str(tmp_path / "pictures"))
    return tmp_path


async def _stored_edition(
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    user = await make_user(session)
    remember_origin(URL, _png())
    profile = await _picture_paper(session, user_id=user)
    edition_id = await publish(session, profile, monkeypatch)
    await session.commit()
    return user, profile, edition_id


async def _recipe(session: AsyncSession, edition_id: uuid.UUID) -> dict[str, Any]:
    found = await session.scalar(
        text("SELECT replay_recipe FROM editions WHERE id = :e"), {"e": edition_id}
    )
    return dict(cast("Mapping[str, Any]", found))


async def _replace_plan(
    session: AsyncSession, *, edition_id: uuid.UUID, user_id: uuid.UUID, document: dict[str, Any]
) -> None:
    await session.execute(
        text(
            "DELETE FROM edition_page_plans WHERE edition_id = :e AND user_id = :u"
            " AND frame_id = :f"
        ),
        {"e": edition_id, "u": user_id, "f": document["frame_id"]},
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
            " VALUES (:e, :u, :f, CAST(:p AS jsonb))"
        ),
        {
            "e": edition_id,
            "u": user_id,
            "f": document["frame_id"],
            "p": json.dumps(document),
        },
    )


async def _copy_picture_rows(
    session: AsyncSession, *, source_id: uuid.UUID, new_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    await session.execute(
        text(
            "INSERT INTO edition_pictures (edition_id, user_id, digest, source_digest,"
            " input_digest, transform, source_transform, source_url, credit, media_type,"
            " width_px, height_px, bytes)"
            " SELECT :new, user_id, digest, source_digest, input_digest, transform,"
            " source_transform, source_url, credit, media_type, width_px, height_px, bytes"
            " FROM edition_pictures WHERE edition_id = :source AND user_id = :u"
        ),
        {"new": new_id, "source": source_id, "u": user_id},
    )
    await session.commit()


async def _clone_with_rows(
    session: AsyncSession,
    *,
    source_id: uuid.UUID,
    user_id: uuid.UUID,
    paper_id: uuid.UUID,
    number: int,
    recipe_mutation=None,
    resign: bool = True,
) -> uuid.UUID:
    new_id = await clone_edition(
        session,
        source_id=source_id,
        user_id=user_id,
        paper_id=paper_id,
        number=number,
        recipe_mutation=recipe_mutation,
        resign=resign,
    )
    await _copy_picture_rows(session, source_id=source_id, new_id=new_id, user_id=user_id)
    return new_id


async def test_no_picture_recipe_omits_bindings_and_replays_match(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    recipe = await _recipe(session, edition_id)
    assert "rendition_bindings" not in recipe
    assert recipe["recipe_digest"].startswith("sha256:")
    body = {key: value for key, value in recipe.items() if key != "recipe_digest"}
    assert recipe_digest(body) == recipe["recipe_digest"]
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match" and receipt.complete is True


async def test_picture_publication_freezes_bindings_and_recipe_replay_matches(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, _profile, edition_id = await _stored_edition(session, monkeypatch)
    before = await snapshot(session, edition_id)
    recipe = cast("dict[str, Any]", before["recipe"])
    bindings = cast("list[dict[str, Any]]", recipe["rendition_bindings"])
    addresses = [str(one["address_sha256"]) for one in bindings]
    assert addresses == sorted(addresses)
    stored = next(one for one in bindings if one["address_sha256"] == _address())
    assert stored["state"] == "stored"
    row = (
        (
            await session.execute(
                text(
                    "SELECT digest, source_digest, input_digest, transform, media_type,"
                    " width_px, height_px, bytes FROM edition_pictures"
                    " WHERE edition_id = :e AND user_id = :u"
                ),
                {"e": edition_id, "u": user},
            )
        )
        .mappings()
        .one()
    )
    assert stored["digest"] == row["digest"]
    assert stored["source_digest"] == row["source_digest"]
    assert stored["input_digest"] == row["input_digest"]
    assert stored["transform"] == row["transform"] == "rendition-v1"
    assert stored["media_type"] == row["media_type"] == "image/webp"
    assert stored["stored_px"] == [row["width_px"], row["height_px"]]
    assert stored["bytes"] == len(cast("bytes", row["bytes"]))
    assert URL not in json.dumps(recipe)
    parsed = ReplayRecipe.model_validate(recipe)
    assert parsed.body() == {key: value for key, value in recipe.items() if key != "recipe_digest"}
    assert parsed.identity_digest_ok()
    assert recipe["identity"]["identity_digest"] == identity_body_digest(parsed.identity)
    assert len(Base.tables) == 43
    plans = [json.loads(str(entry["p"])) for entry in cast("list[dict[str, Any]]", before["plans"])]
    assert plans and all(str(plan["schema_version"]) == "16" for plan in plans)
    printed = [node for plan in plans for node in _picture_nodes(plan)]
    assert printed and all(node["picture_rendition"]["state"] == "stored" for node in printed)

    await auth(client, session, user)
    render = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert render.status_code == 200, render.text
    assert render.json()["status"] == "match"
    etag = render.headers.get("etag")
    assert etag
    again = await client.get(
        f"/v1/editions/{edition_id}/replay",
        params={"level": "render"},
        headers={"If-None-Match": etag},
    )
    assert again.status_code == 304
    answer = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "recipe"})
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["status"] == "match", body
    assert body["complete"] is True
    assert "private" in answer.headers["cache-control"]
    assert "no-store" in answer.headers["cache-control"]
    assert answer.headers.get("etag") is None
    states = {check["name"]: check["state"] for check in body["checks"]}
    for name in ("recipe", "recipe_digest", "materials", "plan", "wire", "manifest"):
        assert states[name] == "pass"
    await auth(client, session, user)
    exported = await export_account(session, user_id=user)
    [row_export] = [
        entry for entry in exported["packet"]["editions"] if str(entry["id"]) == str(edition_id)
    ]
    assert row_export["replay_recipe"]["rendition_bindings"] == recipe["rendition_bindings"]

    import socket

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("replay must never open a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match" and receipt.complete is True
    after = await snapshot(session, edition_id)
    assert after == before


async def test_missing_only_picture_plan_matches_from_recipe_bindings(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    source = _png()
    remember_origin(URL, source)
    PictureBytesStore.at().path(URL).unlink()
    profile = await _picture_paper(session, user_id=user)
    edition_id = await publish(session, profile, monkeypatch)
    await session.commit()
    assert (
        await session.scalar(
            text("SELECT count(*) FROM edition_pictures WHERE edition_id = :e AND user_id = :u"),
            {"e": edition_id, "u": user},
        )
        == 0
    )
    recipe = await _recipe(session, edition_id)
    bindings = cast("list[dict[str, Any]]", recipe["rendition_bindings"])
    assert bindings
    missing = next(one for one in bindings if one["address_sha256"] == _address())
    assert missing["state"] == "missing"
    assert missing["cause"] == "source_unavailable"
    assert missing["source_digest"] == hashlib.sha256(source).hexdigest()
    assert recipe["identity"]["materials"]["renditions"] is None
    plan_rows = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan FROM edition_page_plans"
                    " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id"
                ),
                {"e": edition_id, "u": user},
            )
        )
        .mappings()
        .all()
    )
    printed = [
        node
        for entry in plan_rows
        for node in _picture_nodes(cast("dict[str, Any]", entry["page_plan"]))
    ]
    assert printed
    for node in printed:
        assert node["picture_rendition"]["state"] == "missing"
        assert node["picture_rendition"]["digest"] is None
        reasons = [
            one
            for one in node["picture_scale"]["reasons"]
            if one["code"] == "art.rendition.missing"
        ]
        assert reasons == [
            {
                "kind": "art",
                "code": "art.rendition.missing",
                "params": {"cause": "source_unavailable"},
            }
        ]
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "match" and receipt.complete is True
    assert _states(receipt)["plan"] == "pass"
    assert _states(receipt)["wire"] == "pass"
    assert _states(receipt)["manifest"] == "pass"


async def test_old_recipe_without_bindings_fails_closed_on_bound_picture_plan(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, profile, edition_id = await _stored_edition(session, monkeypatch)
    old = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile,
        number=2,
        recipe_mutation=lambda doc: doc.pop("rendition_bindings", None),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=old, level="recipe")
    assert receipt is not None and receipt.status == "unavailable" and receipt.complete is False
    assert _states(receipt)["materials"] == "fail"
    missing = next(reason for reason in receipt.reasons if reason.code == "rendition_missing")
    assert missing.params == {"address_sha256": _address(), "scope": "recipe_bindings"}


async def test_tampered_stored_plan_attachment_is_not_copied(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, _profile, edition_id = await _stored_edition(session, monkeypatch)
    plan_rows = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan FROM edition_page_plans"
                    " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id"
                ),
                {"e": edition_id, "u": user},
            )
        )
        .mappings()
        .all()
    )
    tampered = 0
    for entry in plan_rows:
        document = copy.deepcopy(cast("dict[str, Any]", entry["page_plan"]))
        nodes = list(_picture_nodes(document))
        if not nodes:
            continue
        for node in nodes:
            node["picture_rendition"].update(
                {
                    "digest": "1" * 64,
                    "source_digest": "2" * 64,
                    "w_px": 999,
                    "stored_px": [1, 1],
                }
            )
            node["picture_scale"]["reasons"].append(
                {"kind": "art", "code": "art.rendition.missing", "params": {"cause": "too_large"}}
            )
            tampered += 1
        await _replace_plan(session, edition_id=edition_id, user_id=user, document=document)
    assert tampered > 0
    await session.commit()
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "diverged" and receipt.complete is True
    states = _states(receipt)
    assert states["plan"] == "fail"
    assert states["wire"] == "pass"
    assert states["manifest"] == "pass"
    assert "plan_differs" in _codes(receipt)
    assert "wire_differs" not in _codes(receipt)


async def test_missing_edition_picture_row_is_unavailable(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, _profile, edition_id = await _stored_edition(session, monkeypatch)
    await session.execute(
        text("DELETE FROM edition_pictures WHERE edition_id = :e AND user_id = :u"),
        {"e": edition_id, "u": user},
    )
    await session.commit()
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "unavailable" and receipt.complete is False
    assert _states(receipt)["materials"] == "fail"
    reason = next(one for one in receipt.reasons if one.code == "rendition_missing")
    assert reason.params == {"address_sha256": _address()}


async def _replace_picture_row(
    session: AsyncSession,
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    changes: Mapping[str, object],
) -> None:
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
    values: dict[str, Any] = {**{str(key): value for key, value in row.items()}, **changes}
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


async def test_mismatched_picture_row_diverges_with_field_reason(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, _profile, edition_id = await _stored_edition(session, monkeypatch)
    await _replace_picture_row(
        session, edition_id=edition_id, user_id=user, changes={"source_digest": "0" * 64}
    )
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "diverged" and receipt.complete is True
    assert _states(receipt)["materials"] == "fail"
    assert any(
        reason.code == "rendition_digest_differs"
        and reason.params == {"address_sha256": _address(), "field": "source_digest"}
        for reason in receipt.reasons
    )


async def test_corrupt_picture_row_bytes_diverge_with_field_reason(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, _profile, edition_id = await _stored_edition(session, monkeypatch)
    row = (
        (
            await session.execute(
                text("SELECT bytes FROM edition_pictures WHERE edition_id = :e AND user_id = :u"),
                {"e": edition_id, "u": user},
            )
        )
        .mappings()
        .one()
    )
    body = cast("bytes", row["bytes"])
    corrupt = bytes([body[0] ^ 0xFF]) + body[1:]
    await _replace_picture_row(
        session, edition_id=edition_id, user_id=user, changes={"bytes": corrupt}
    )
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None and receipt.status == "diverged" and receipt.complete is True
    assert any(
        reason.code == "rendition_digest_differs"
        and reason.params == {"address_sha256": _address(), "field": "digest"}
        for reason in receipt.reasons
    )


async def test_resigned_binding_identity_mismatch_is_recipe_invalid(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, profile, edition_id = await _stored_edition(session, monkeypatch)
    bad = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile,
        number=2,
        recipe_mutation=lambda doc: doc["rendition_bindings"][0].update({"digest": "d" * 64}),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=bad, level="recipe")
    assert receipt is not None and receipt.status == "unavailable" and receipt.complete is False
    assert "recipe_invalid" in _codes(receipt)


async def test_resigned_binding_row_mismatch_diverges_rendition_digest_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, profile, edition_id = await _stored_edition(session, monkeypatch)
    bad = await _clone_with_rows(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile,
        number=2,
        recipe_mutation=lambda doc: doc["rendition_bindings"][0].update({"stored_px": [1, 1]}),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=bad, level="recipe")
    assert receipt is not None and receipt.status == "diverged" and receipt.complete is True
    assert any(
        reason.code == "rendition_digest_differs"
        and reason.params.get("address_sha256") == _address()
        and reason.params.get("field") == "stored_px"
        for reason in receipt.reasons
    )


async def test_resigned_binding_wrong_address_plan_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, profile, edition_id = await _stored_edition(session, monkeypatch)
    bad = await _clone_with_rows(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile,
        number=2,
        recipe_mutation=lambda doc: doc["rendition_bindings"][0].update(
            {"address_sha256": "f" * 64}
        ),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=bad, level="recipe")
    assert receipt is not None and receipt.status == "diverged" and receipt.complete is True
    assert "plan_differs" in _codes(receipt)


async def test_resigned_missing_binding_cause_plan_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    remember_origin(URL, _png())
    PictureBytesStore.at().path(URL).unlink()
    profile = await _picture_paper(session, user_id=user)
    edition_id = await publish(session, profile, monkeypatch)
    await session.commit()
    bad = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile,
        number=2,
        recipe_mutation=lambda doc: doc["rendition_bindings"][0].update({"cause": "not_decodable"}),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=bad, level="recipe")
    assert receipt is not None and receipt.status == "diverged" and receipt.complete is True
    assert "plan_differs" in _codes(receipt)


async def test_unresigned_binding_tamper_is_recipe_digest_mismatch(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user, profile, edition_id = await _stored_edition(session, monkeypatch)
    bad = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile,
        number=2,
        recipe_mutation=lambda doc: doc["rendition_bindings"][0].update({"stored_px": [1, 1]}),
        resign=False,
    )
    receipt = await replay_edition(session, user_id=user, edition_id=bad, level="recipe")
    assert receipt is not None and receipt.status == "unavailable" and receipt.complete is False
    assert "recipe_digest_mismatch" in _codes(receipt)
