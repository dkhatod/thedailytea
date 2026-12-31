"""Recipe replay is bound to frozen picture facts and fails closed when they are missing."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.picture_facts import PictureCapacity, facts_for
from app.services.edition_replay import replay_edition
from app.services.picture_facts_store import PictureFactsStore
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user
from tests.test_edition_replay_db import NOW, publish

pytestmark = pytest.mark.slow

URL = "https://example.test/frozen-store-picture.jpg"


def _codes(receipt) -> set[str]:
    return {str(reason.code) for reason in receipt.reasons}


async def _picture_paper(session: AsyncSession, *, user_id: uuid.UUID) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id)
    source = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user_id, profile_id=profile, source_id=source, alias="alpha")
    await seed_item(
        session,
        user_id=user_id,
        source_id=source,
        external_id="picture-entry",
        title="Harbour picture note",
        url="https://example.test/entry-picture",
        published_at=NOW,
        payload={
            "title": "Harbour picture note",
            "summary": "the harbour board met.",
            "author": "Ana Ruiz",
            "published_at": NOW.isoformat(),
            "image": {"url": URL, "unmeasured_reason": "skipped"},
            "body": [
                {"kind": "paragraph", "text": "Harbour picture note: the board met."},
                {"kind": "paragraph", "text": "Tickets stay the same. " * 60},
            ],
        },
    )
    await session.flush()
    return profile


def _measured_fact() -> dict[str, object]:
    return facts_for(
        url=URL,
        capacity=PictureCapacity(px_w=1200, px_h=800, sharpness=0.5, contrast=0.4),
        measured=True,
        content_hash="e" * 64,
    ).model_dump(mode="json")


async def test_recipe_replay_ignores_facts_measured_after_publication(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    user = await make_user(session)
    profile = await _picture_paper(session, user_id=user)
    edition_id = await publish(session, profile, monkeypatch)
    await session.commit()

    PictureFactsStore.at().write(URL, _measured_fact(), content_digest="e" * 64)
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None
    assert receipt.status == "match", _codes(receipt)


async def test_recipe_replay_fails_closed_when_frozen_derived_facts_are_missing(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    warm = tmp_path / "warm"
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(warm))
    PictureFactsStore.at().write(URL, _measured_fact(), content_digest="e" * 64)
    user = await make_user(session)
    profile = await _picture_paper(session, user_id=user)
    edition_id = await publish(session, profile, monkeypatch)
    await session.commit()

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "cold-empty"))
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="recipe")
    assert receipt is not None
    assert receipt.status == "unavailable"
    assert receipt.complete is False
    assert "picture_facts_differs" in _codes(receipt)


BODY = "https://example.test/frozen-store-body.jpg"


async def test_publication_freezes_lead_and_body_picture_facts(
    session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib

    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path / "derived"))
    for url in (URL, BODY):
        fact = facts_for(
            url=url,
            capacity=PictureCapacity(px_w=1200, px_h=800, sharpness=0.5, contrast=0.4),
            measured=True,
            content_hash="e" * 64,
        ).model_dump(mode="json")
        PictureFactsStore.at().write(url, fact, content_digest="e" * 64)
    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    source = await seed_source(session, user_id=user, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user, profile_id=profile, source_id=source, alias="alpha")
    await seed_item(
        session,
        user_id=user,
        source_id=source,
        external_id="body-picture-entry",
        title="Harbour body picture note",
        url="https://example.test/entry-body-picture",
        published_at=NOW,
        payload={
            "title": "Harbour body picture note",
            "summary": "the harbour board met.",
            "author": "Ana Ruiz",
            "published_at": NOW.isoformat(),
            "body": [
                {"kind": "paragraph", "text": "Harbour body picture note: the board met."},
                {"kind": "image", "url": BODY, "unmeasured_reason": "skipped"},
                {"kind": "paragraph", "text": "Tickets stay the same. " * 60},
            ],
        },
    )
    await session.flush()
    edition_id = await publish(session, profile, monkeypatch)
    await session.commit()
    recipe = await session.scalar(
        text("SELECT replay_recipe FROM editions WHERE id = :e"), {"e": edition_id}
    )
    addresses = {row["address_sha256"] for row in recipe["identity"]["materials"]["picture_facts"]}
    assert hashlib.sha256(BODY.encode("utf-8")).hexdigest() in addresses
