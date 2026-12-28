"""Disposable-Postgres witnesses for the bounded render-receipt cache."""

from __future__ import annotations

import gzip
import json
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.composition_identity import ReplayReceipt
from app.services import edition_artifacts
from app.services.edition_replay import replay_edition
from app.services.render_receipt_cache import render_receipt_cache
from tests.support import make_user
from tests.test_edition_replay_db import auth, paper, publish

pytestmark = pytest.mark.slow


@pytest.fixture(autouse=True)
def _clean_cache():
    render_receipt_cache.clear()
    yield
    render_receipt_cache.clear()


def _codes(receipt: ReplayReceipt) -> set[str]:
    return {str(reason.code) for reason in receipt.reasons}


@pytest.fixture()
def proof_counter(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    calls = [0]
    original = edition_artifacts.verify_wire_plan_correspondence

    def counting(*args: object, **kwargs: object) -> object:
        calls[0] += 1
        return original(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(edition_artifacts, "verify_wire_plan_correspondence", counting)
    return calls


async def test_render_receipt_reuses_the_loaded_edition_row(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=2)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()

    async def forbidden(*args: object, **kwargs: object) -> object:
        raise AssertionError("render receipt re-read the edition row")

    monkeypatch.setattr(edition_artifacts, "_read_row", forbidden)
    receipt = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert receipt is not None
    assert receipt.status == "match"


async def test_render_receipt_cache_hit_and_invalidation_on_same_edition_tamper(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, proof_counter: list[int]
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=2)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()

    first = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert first is not None and first.status == "match"
    assert proof_counter[0] == 1
    second = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert second == first
    assert proof_counter[0] == 1

    wire = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_n, gzip, etag FROM edition_plan_wire"
                    " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id, page_n LIMIT 1"
                ),
                {"e": edition_id, "u": user},
            )
        )
        .mappings()
        .one()
    )
    document = json.loads(gzip.decompress(bytes(wire["gzip"])))
    document["pages"] = list(document.get("pages", []))[:0]
    tampered = gzip.compress(
        json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(),
        mtime=0,
    )
    await session.execute(
        text(
            "DELETE FROM edition_plan_wire WHERE edition_id = :e AND user_id = :u"
            " AND frame_id = :f AND page_n = :n"
        ),
        {"e": edition_id, "u": user, "f": wire["frame_id"], "n": wire["page_n"]},
    )
    await session.execute(
        text(
            "INSERT INTO edition_plan_wire (edition_id, user_id, frame_id, page_n, gzip, etag)"
            " VALUES (:e, :u, :f, :n, CAST(:g AS bytea), :etag)"
        ),
        {
            "e": edition_id,
            "u": user,
            "f": wire["frame_id"],
            "n": wire["page_n"],
            "g": tampered,
            "etag": wire["etag"],
        },
    )
    await session.commit()

    third = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert third is not None
    assert third.status == "diverged"
    assert "wire_differs" in _codes(third)
    assert proof_counter[0] == 2
    fourth = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert fourth == third
    assert proof_counter[0] == 2

    plan_row = (
        (
            await session.execute(
                text(
                    "SELECT frame_id, page_plan::text AS plan FROM edition_page_plans"
                    " WHERE edition_id = :e AND user_id = :u ORDER BY frame_id LIMIT 1"
                ),
                {"e": edition_id, "u": user},
            )
        )
        .mappings()
        .one()
    )
    changed = json.loads(plan_row["plan"])
    changed["tampered"] = True
    await session.execute(
        text(
            "DELETE FROM edition_page_plans WHERE edition_id = :e AND user_id = :u"
            " AND frame_id = :f"
        ),
        {"e": edition_id, "u": user, "f": plan_row["frame_id"]},
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
            " VALUES (:e, :u, :f, CAST(:p AS jsonb))"
        ),
        {"e": edition_id, "u": user, "f": plan_row["frame_id"], "p": json.dumps(changed)},
    )
    await session.commit()

    fifth = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert fifth is not None
    assert fifth.status == "diverged"
    assert "plan_differs" in _codes(fifth)
    assert proof_counter[0] == 3


async def test_render_receipt_cache_revalidates_shipped_assets(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, proof_counter: list[int]
) -> None:
    user = await make_user(session)
    profile_id, _ = await paper(session, user_id=user, items=2)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    values = iter(["assets-a", "assets-a", "assets-b", "assets-b"])
    monkeypatch.setattr("app.services.replay_receipt.shipped_assets_digest", lambda: next(values))
    first = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert first is not None and first.status == "match"
    second = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert second == first
    assert proof_counter[0] == 1
    third = await replay_edition(session, user_id=user, edition_id=edition_id, level="render")
    assert third == first
    assert proof_counter[0] == 2


async def test_warm_cache_keeps_etag_parity_and_foreign_404(
    client: httpx.AsyncClient,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    proof_counter: list[int],
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    profile_id, _ = await paper(session, user_id=owner, items=2)
    edition_id = await publish(session, profile_id, monkeypatch)
    await session.commit()
    await auth(client, session, owner)
    first = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert first.status_code == 200, first.text
    second = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert second.status_code == 200, second.text
    assert second.headers["etag"] == first.headers["etag"]
    assert second.json() == first.json()
    assert proof_counter[0] == 1
    cached = await client.get(
        f"/v1/editions/{edition_id}/replay",
        params={"level": "render"},
        headers={"If-None-Match": first.headers["etag"]},
    )
    assert cached.status_code == 304
    await auth(client, session, stranger)
    foreign = await client.get(f"/v1/editions/{edition_id}/replay", params={"level": "render"})
    assert foreign.status_code == 404
    unknown = await client.get(f"/v1/editions/{uuid.uuid4()}/replay", params={"level": "render"})
    assert unknown.status_code == 404
    assert proof_counter[0] == 1
