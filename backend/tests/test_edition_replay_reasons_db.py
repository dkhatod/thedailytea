"""Replay reason witnesses on disposable Postgres: recipe and render receipts."""

from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.composition_identity import ReplayReceipt
from app.services.edition_replay import replay_edition
from tests.support import make_user
from tests.test_edition_replay_db import clone_edition, paper, publish

pytestmark = pytest.mark.slow

ZERO_DIGEST = "sha256:" + "0" * 64


def _codes(receipt: ReplayReceipt) -> set[str]:
    return {str(reason.code) for reason in receipt.reasons}


async def test_render_receipt_states_scope_render_only(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert receipt is not None
    assert receipt.status == "match"
    assert "scope_render_only" in _codes(receipt)


async def test_render_receipt_unsupported_renderer_is_diverged(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    unsupported = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=2,
        plan_schema_version=999,
        renderer_version="page-plan/999",
    )
    receipt = await replay_edition(session, user_id=user, edition_id=unsupported, level="render")
    assert receipt is not None
    assert receipt.status == "diverged"
    assert {check.name: check.state for check in receipt.checks}["engine"] == "fail"
    stages = {stage.name: stage.state for stage in receipt.stages}
    assert stages["artifacts"] == "fail"
    assert stages["verify"] == "fail"
    assert "engine_differs" in _codes(receipt)


async def test_render_receipt_unknown_artifact_failure_uses_render_verify_failed(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()

    async def unclassified_report(*args: object, **kwargs: object) -> dict[str, object]:
        return {"failures": [{"kind": "diagnostic", "code": "unclassified_failure"}]}

    monkeypatch.setattr("app.services.replay_receipt.verify_edition_artifacts", unclassified_report)
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert receipt is not None
    assert receipt.status == "diverged"
    codes = {str(reason.code) for reason in receipt.reasons}
    assert "render_verify_failed" in codes
    detail = next(reason for reason in receipt.reasons if reason.code == "render_verify_failed")
    assert detail.params == {"kind": "diagnostic", "code": "unclassified_failure"}


async def test_recipe_replay_engine_revision_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    monkeypatch.setattr(
        "app.services.edition_replay_recipe.engine_revision_for_publish", lambda: "rev-next"
    )
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None
    assert receipt.status == "diverged"
    assert "engine_revision_differs" in _codes(receipt)
    detail = next(reason for reason in receipt.reasons if reason.code == "engine_revision_differs")
    assert detail.params == {"recorded": "rev-test", "current": "rev-next"}


async def test_recipe_replay_frozen_layout_mismatch_is_manifest_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    cloned = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=2,
        recipe_mutation=lambda doc: doc.update({"frozen_layout_digest": ZERO_DIGEST}),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=cloned, level="recipe")
    assert receipt is not None
    assert receipt.status == "diverged"
    assert "manifest_differs" in _codes(receipt)
    detail = next(reason for reason in receipt.reasons if reason.code == "manifest_differs")
    assert detail.params == {"scope": "frozen_layout"}


async def test_recipe_replay_material_mismatch_is_material_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()

    def tamper_material(doc: dict) -> None:
        doc["editorial"]["pool"][0]["content_hash"] = "0" * 64

    cloned = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=2,
        recipe_mutation=tamper_material,
    )
    receipt = await replay_edition(session, user_id=user, edition_id=cloned, level="recipe")
    assert receipt is not None
    assert receipt.status == "diverged"
    assert "material_differs" in _codes(receipt)
    detail = next(reason for reason in receipt.reasons if reason.code == "material_differs")
    assert detail.params.get("item_version_id")


async def test_recipe_replay_rendition_mismatch_is_rendition_digest_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.execute(
        text(
            "INSERT INTO edition_pictures (edition_id, user_id, digest, source_digest,"
            " input_digest, transform, source_url, media_type, width_px, height_px, bytes)"
            " VALUES (:e, :u, :d, :d, :d, :t, :url, :media, 1, 1, CAST(:body AS bytea))"
        ),
        {
            "e": edition_id,
            "u": user,
            "d": "a" * 64,
            "t": "rendition-v1",
            "url": "https://example.test/picture.webp",
            "media": "image/webp",
            "body": b"RIFF0000WEBP",
        },
    )
    await session.commit()
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None
    assert receipt.status == "diverged"
    assert "rendition_digest_differs" in _codes(receipt)


async def test_recipe_replay_wire_mismatch_is_wire_differs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=1)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    cloned = await clone_edition(
        session,
        source_id=edition_id,
        user_id=user,
        paper_id=profile_id,
        number=2,
        wire_mutation=lambda frame, page_n, body, etag: (body, '"' + "0" * 64 + '"'),
    )
    receipt = await replay_edition(session, user_id=user, edition_id=cloned, level="recipe")
    assert receipt is not None
    assert receipt.status == "diverged"
    assert "wire_differs" in _codes(receipt)
    detail = next(reason for reason in receipt.reasons if reason.code == "wire_differs")
    assert isinstance(detail.params.get("frame"), str)
    assert isinstance(detail.params.get("page_n"), int)
