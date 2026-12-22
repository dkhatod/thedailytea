"""A paywall claim is content, all the way through ingestion (ADR-0070).

The gate is only as good as the version it reads. A claim that never reaches a
stored version is a proof the paper cannot use, so these cases go through the
real path — plugin result, `run_ingest`, the hash diff in
`app.core.ingest_versions`, the latest version `load_pool` reads — and assert on
what the paper ends up with.

Three transitions matter, and each failed before `paywall` joined STABLE_FIELDS:

- absent → unverified: an item stored before the claim existed must stop printing
  once its proof is lost, not keep printing on its old hash.
- full → unknown: a free post whose proof is lost stops printing.
- unknown → full: the reverse, so a recovery prints again.
"""

from __future__ import annotations

import types
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.paywall import Verdict, classify, verdict
from app.plugins.host import LoadedPlugin
from app.plugins.sdk import PluginManifest
from app.repositories.editions import EditionReadRepo
from app.services.ingest import run_ingest
from app.services.ingest_store import CONTENT_HASH_VERSION
from tests.compose_fixtures import link_source, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)


def claim(state: str, body: str) -> dict[str, object]:
    return {"state": state, "body": body, "audience": None}


def _item(paywall: dict[str, object] | None, *, title: str = "One") -> dict[str, object]:
    payload: dict[str, object] = {
        "summary": "Deck.",
        "body": [{"kind": "paragraph", "text": "Body."}],
    }
    if paywall is not None:
        payload["paywall"] = paywall
    return {
        "type": "article",
        "schema_version": 1,
        "external_id": "one",
        "title": title,
        "url": "https://example.com/one",
        "published_at": datetime(2026, 1, 1, tzinfo=UTC),
        "payload": payload,
    }


def _plugin(item: dict[str, object]) -> LoadedPlugin:
    module = types.ModuleType("paywalldemo")

    async def fetch(ctx, config) -> object:
        return [item]

    module.fetch = fetch  # type: ignore[attr-defined]
    return LoadedPlugin(
        manifest=PluginManifest(
            id="paywalldemo",
            name="Paywall Demo",
            version="1",
            sdk=">=1.5",
            produces=("article@1",),
        ),
        module=module,
        source="builtin",
        path=Path("paywalldemo"),
    )


async def _source(session: AsyncSession, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    await session.execute(
        text("UPDATE sources SET plugin_id = 'paywalldemo' WHERE id = :id"), {"id": source_id}
    )
    return profile, source_id


async def _run(
    session: AsyncSession, user_id: uuid.UUID, source_id: uuid.UUID, item: dict[str, object]
):
    async with httpx.AsyncClient() as http:
        result = await run_ingest(
            session,
            user_id=user_id,
            source_id=source_id,
            plugins={"paywalldemo": _plugin(item)},
            http=http,
        )
    await session.commit()
    return result


async def _latest(session: AsyncSession, user_id: uuid.UUID) -> tuple[dict[str, object], int]:
    """The latest version's payload, and the hash version it was written with."""
    row = await session.execute(
        text(
            "SELECT payload, content_hash_version FROM item_versions"
            " WHERE user_id = :u ORDER BY fetched_at DESC, id DESC LIMIT 1"
        ),
        {"u": user_id},
    )
    one = row.mappings().one()
    payload = one["payload"] if isinstance(one["payload"], dict) else {}
    return payload, int(one["content_hash_version"])


async def _versions(session: AsyncSession, user_id: uuid.UUID) -> int:
    return int(
        await session.scalar(
            text("SELECT count(*) FROM item_versions WHERE user_id = :u"), {"u": user_id}
        )
        or 0
    )


async def test_a_lost_proof_appends_a_version_and_stops_the_item_printing(
    session: AsyncSession,
) -> None:
    """Absent → unverified, with the rendered content otherwise identical."""
    user_id = await make_user(session)
    profile, source_id = await _source(session, user_id)

    await _run(session, user_id, source_id, _item(None))
    assert await _versions(session, user_id) == 1
    first, _ = await _latest(session, user_id)
    assert verdict(classify(first)) is Verdict.PRINTABLE

    await _run(session, user_id, source_id, _item(claim("unverified", "unknown")))
    assert await _versions(session, user_id) == 2, "the claim is content: a version must follow"
    latest, hash_version = await _latest(session, user_id)
    stored = latest["paywall"]
    assert isinstance(stored, dict) and stored["state"] == "unverified"
    # The stored row carries the current hash version (the allowlist has
    # grown since paywall joined it at v3: topics/coverage, then open_at).
    assert hash_version == CONTENT_HASH_VERSION

    # And the paper reads that latest version, so it refuses the item.
    loaded = await EditionReadRepo(session).load_pool(
        profile_id=profile, user_id=user_id, source_ids=[source_id], now=NOW
    )
    assert loaded.candidates == []
    assert loaded.refused_counts["alpha"]["refused_unverified"] == 1


async def test_proof_recovered_appends_a_version_and_prints_again(
    session: AsyncSession,
) -> None:
    """Unknown → full, so a source that starts answering recovers its posts."""
    user_id = await make_user(session)
    profile, source_id = await _source(session, user_id)

    await _run(session, user_id, source_id, _item(claim("unverified", "unknown")))
    await _run(session, user_id, source_id, _item(claim("free", "full")))
    assert await _versions(session, user_id) == 2

    loaded = await EditionReadRepo(session).load_pool(
        profile_id=profile, user_id=user_id, source_ids=[source_id], now=NOW
    )
    assert [c.title for c in loaded.candidates] == ["One"]
    assert loaded.refused_counts["alpha"]["printable"] == 1


async def test_an_unchanged_claim_appends_nothing(session: AsyncSession) -> None:
    """The allowlist is still a change test: a re-fetch of the same answer is quiet."""
    user_id = await make_user(session)
    _, source_id = await _source(session, user_id)
    await _run(session, user_id, source_id, _item(claim("free", "full")))
    await _run(session, user_id, source_id, _item(claim("free", "full")))
    assert await _versions(session, user_id) == 1
