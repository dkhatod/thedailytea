"""Qualification evidence (slice B3 stage 1): decisions stored at publication.

The consumer is `QualificationRepo.as_of`: what matched under the
instructions in force then, after those instructions changed. Real
Postgres, real compose path, DB-level pair rejects in addition to the
application's 404s. Marked `slow`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.qualifications import QualificationRepo
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse edition sweep
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)

CAP_ONE_LAYOUT = {
    "schema": 1,
    "name": "Test layout",
    "sections": [
        {
            "key": "lead",
            "title": "Top story",
            "span": 8,
            "style": "lead",
            "feed": {"aliases": ["alpha"]},
            "window": "24h",
            "rank": "newest_first",
            "cap": 1,
        }
    ],
}


async def _paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    alias: str = "alpha",
    layout: dict | None = None,
) -> tuple[uuid.UUID, uuid.UUID]:
    profile = await seed_profile(session, user_id=user_id, layout=layout)
    source_id = await seed_source(session, user_id=user_id, alias=alias)
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias=alias
    )
    return profile, source_id


async def _compose(session: AsyncSession, profile_id: uuid.UUID) -> uuid.UUID:
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    return edition_id


async def _seed(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    external_id: str,
    title: str,
    published_at: datetime,
) -> tuple[uuid.UUID, uuid.UUID]:
    return await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=external_id,
        title=title,
        url=f"https://a.example/{external_id}",
        published_at=published_at,
    )


async def test_same_version_evaluated_once_per_paper(session: AsyncSession) -> None:
    """One version, two papers: two independent decisions, matches in both."""
    user = await make_user(session)
    paper_a, source_a = await _paper(session, user_id=user)
    paper_b, _ = await _paper(session, user_id=user, alias="beta")
    # Both papers follow the same source row: link B to A's source instead of
    # seeding a second one, by reusing source_a through a fresh link.
    await link_source(session, user_id=user, profile_id=paper_b, source_id=source_a, alias="alpha")
    _item_id, version_id = await _seed(
        session,
        user_id=user,
        source_id=source_a,
        external_id="a1",
        title="Alpha one",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()

    await _compose(session, paper_a)
    await _compose(session, paper_b)

    repo = QualificationRepo(session, user_id=user)
    at = datetime.now(UTC)
    by_a = await repo.as_of(profile_id=paper_a, item_version_ids=[version_id], at=at)
    by_b = await repo.as_of(profile_id=paper_b, item_version_ids=[version_id], at=at)
    decision_a = by_a[version_id]
    decision_b = by_b[version_id]
    assert decision_a.qualification_id != decision_b.qualification_id
    assert "matched_feed" in {m["code"] for m in decision_a.matches}
    assert "matched_feed" in {m["code"] for m in decision_b.matches}
    # The other reader has no decisions at all: empty, never theirs.
    stranger = await make_user(session)
    assert (
        await QualificationRepo(session, user_id=stranger).as_of(
            profile_id=paper_a, item_version_ids=[version_id], at=at
        )
        == {}
    )


async def test_recompose_cannot_inflate_decisions(session: AsyncSession) -> None:
    """Same instructions, second edition: the first version's decision is
    stored once; the new version's decision carries the same fingerprint."""
    user = await make_user(session)
    paper, source_id = await _paper(session, user_id=user)
    _i1, v1 = await _seed(
        session,
        user_id=user,
        source_id=source_id,
        external_id="a1",
        title="Alpha one",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    await _compose(session, paper)

    _i2, v2 = await _seed(
        session,
        user_id=user,
        source_id=source_id,
        external_id="a2",
        title="Alpha two",
        published_at=NOW - timedelta(minutes=30),
    )
    await session.commit()
    await _compose(session, paper)

    rows = await session.execute(
        text(
            "SELECT item_version_id, evidence_key FROM qualifications"
            " WHERE user_id = :u AND profile_id = :p ORDER BY decided_at, evidence_key"
        ),
        {"u": user, "p": paper},
    )
    stored = [(r[0], r[1]) for r in rows]
    assert [v for v, _ in stored] == [v1, v2]
    assert stored[0][1] == stored[1][1]  # unchanged instructions, same fingerprint


async def test_changing_only_this_papers_instructions_mints_a_new_decision(
    session: AsyncSession,
) -> None:
    """Priority change in B only: the re-evaluated version gets a new
    decision under the new fingerprint; as-of then still answers with the
    old one, as-of now with the new. Paper A's evidence never moves."""
    user = await make_user(session)
    paper_a, source_a = await _paper(session, user_id=user, layout=CAP_ONE_LAYOUT)
    paper_b = await seed_profile(session, user_id=user, layout=CAP_ONE_LAYOUT)
    await link_source(
        session, user_id=user, profile_id=paper_b, source_id=source_a, alias="alpha", priority=3
    )
    _i_old, v_old = await _seed(
        session,
        user_id=user,
        source_id=source_a,
        external_id="old",
        title="Old story",
        published_at=NOW - timedelta(hours=2),
    )
    _i_new, _v_new = await _seed(
        session,
        user_id=user,
        source_id=source_a,
        external_id="new",
        title="New story",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    # Cap 1: the new story prints, the old one is cut — and being cut, it is
    # not seen, so the next compose re-evaluates it under new instructions.
    await _compose(session, paper_b)
    then = datetime.now(UTC)

    await session.execute(
        text(
            "UPDATE profile_sources SET priority = 5"
            " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
        ),
        {"u": user, "p": paper_b, "s": source_a},
    )
    await session.commit()
    await _compose(session, paper_b)

    repo = QualificationRepo(session, user_id=user)
    history = await repo.history(profile_id=paper_b, item_version_id=v_old)
    assert len(history) == 2
    assert history[0].evidence_key != history[1].evidence_key
    # First decision: cut at the cap. Second: printed (the winner is seen
    # and out of the pool, so the old story leads alone) — the fingerprint
    # change is what separates the two rows, not the outcome.
    assert {m["code"] for m in history[0].matches} == {"cut_cap"}
    assert "matched_feed" in {m["code"] for m in history[1].matches}

    as_of_then = (await repo.as_of(profile_id=paper_b, item_version_ids=[v_old], at=then))[v_old]
    assert as_of_then.qualification_id == history[0].qualification_id
    as_of_now = (
        await repo.as_of(
            profile_id=paper_b,
            item_version_ids=[v_old],
            at=datetime.now(UTC) + timedelta(seconds=1),
        )
    )[v_old]
    assert as_of_now.qualification_id == history[1].qualification_id

    # Paper A was never composed and holds no decision for this version.
    assert (
        await repo.as_of(
            profile_id=paper_a,
            item_version_ids=[v_old],
            at=datetime.now(UTC) + timedelta(seconds=1),
        )
        == {}
    )


async def test_database_rejects_wrong_parent_decisions(session: AsyncSession) -> None:
    """The key proof at the DB level: wrong item, wrong source, foreign
    paper, and a match hanging off another reader's decision all fail."""
    user = await make_user(session)
    paper, source_id = await _paper(session, user_id=user)
    other_source = await seed_source(session, user_id=user, alias="other")
    item_id, version_id = await _seed(
        session,
        user_id=user,
        source_id=source_id,
        external_id="a1",
        title="Alpha one",
        published_at=NOW - timedelta(hours=1),
    )
    other_item, _other_version = await _seed(
        session,
        user_id=user,
        source_id=other_source,
        external_id="b1",
        title="Beta one",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    await _compose(session, paper)

    base = {
        "u": user,
        "p": paper,
        "s": source_id,
        "i": item_id,
        "v": version_id,
        "k": "proof",
    }
    insert_q = (
        "INSERT INTO qualifications (user_id, profile_id, source_id, item_id,"
        " item_version_id, evidence_key) VALUES (:u, :p, :s, :i, :v, :k)"
    )

    async def rejected(sql: str, params: dict) -> None:
        with pytest.raises(IntegrityError):
            async with session.begin_nested():
                await session.execute(text(sql), params)

    await rejected(insert_q, {**base, "i": other_item})  # version belongs to another item
    await rejected(insert_q, {**base, "s": other_source})  # item belongs to another source
    stranger = await make_user(session)
    await rejected(insert_q, {**base, "p": paper, "u": stranger})  # foreign paper+user pair

    decision = (
        await QualificationRepo(session, user_id=user).as_of(
            profile_id=paper, item_version_ids=[version_id], at=datetime.now(UTC)
        )
    )[version_id]
    await rejected(
        "INSERT INTO qualification_matches (user_id, qualification_id, rule_key, reason)"
        " VALUES (:u, :q, 'x:y', '{}'::jsonb)",
        {"u": stranger, "q": decision.qualification_id},
    )
