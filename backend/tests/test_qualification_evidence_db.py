"""Qualification evidence at the curated write path (restored, slice B3).

The consumer is `QualificationRepo.as_of`: what matched under the instructions
in force then, after those instructions changed. `write_edition` records one
decision per printed version under the edition's evidence fingerprint
(`record_qualifications`), and this file proves the guarantee at the curated
consumer with real Postgres: the write rides the edition transaction, the
reasons are the row's structured reasons, recomposing cannot inflate decisions,
changing only one paper's instructions mints a new decision while the other
paper's row stands, and the DB-level pair rejects hold.

Marked `slow`: the guarantees are Postgres ones (JSONB matches, `DISTINCT ON`
as-of, `ON CONFLICT DO NOTHING` dedup and composite foreign keys), so the
disposable test database is required.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.qualifications import QualificationRepo, QualificationView
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse edition sweep
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)


def _payload(title: str) -> dict[str, object]:
    """A feed entry the `rss` facts adapter reads: a body, a summary and a maker."""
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


async def _paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    alias: str = "alpha",
    source_id: uuid.UUID | None = None,
    priority: int = 3,
) -> tuple[uuid.UUID, uuid.UUID]:
    """A paper linked to one `rss` source (`source_id` reuses an existing one)."""
    profile = await seed_profile(session, user_id=user_id)
    if source_id is None:
        source_id = await seed_source(session, user_id=user_id, alias=alias)
        await session.execute(
            text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source_id}
        )
    await link_source(
        session,
        user_id=user_id,
        profile_id=profile,
        source_id=source_id,
        alias=alias,
        priority=priority,
    )
    return profile, source_id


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
        url=f"https://example.test/{external_id}",
        published_at=published_at,
        payload=_payload(title),
    )


async def _compose(session: AsyncSession, profile_id: uuid.UUID) -> uuid.UUID:
    """One compose, committed: each call is its own transaction, as in the worker."""
    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    return edition_id


async def _rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(record) for record in result.mappings().all()]


async def test_an_edition_write_records_one_decision_per_printed_version(
    session: AsyncSession,
) -> None:
    """Every printed version gets a decision under the edition's key, with the row's reasons."""
    user = await make_user(session)
    paper, source_id = await _paper(session, user_id=user)
    for index in range(3):
        await _seed(
            session,
            user_id=user,
            source_id=source_id,
            external_id=f"entry-{index + 1}",
            title=f"Harbour note {index + 1}",
            published_at=NOW,
        )
    await session.commit()
    edition_id = await _compose(session, paper)

    items = await _rows(
        session,
        "SELECT item_version_id, reasons FROM edition_items"
        " WHERE user_id = :u AND edition_id = :e ORDER BY item_version_id",
        u=user,
        e=edition_id,
    )
    assert items, "a curated edition printed items"
    at = datetime.now(UTC) + timedelta(seconds=1)
    decisions = await QualificationRepo(session, user_id=user).as_of(
        profile_id=paper, item_version_ids=[item["item_version_id"] for item in items], at=at
    )
    assert set(decisions) == {item["item_version_id"] for item in items}
    keys = {decision.evidence_key for decision in decisions.values()}
    assert len(keys) == 1 and next(iter(keys))
    for item in items:
        decision = decisions[item["item_version_id"]]
        assert decision.edition_id == edition_id
        assert decision.decided_at <= at
        expected = sorted({f"{r['kind']}:{r['code']}" for r in item["reasons"]})
        assert decision.rule_keys() == tuple(expected)

    # Unknown versions and another reader are empty, never guessed or leaked.
    assert (
        await QualificationRepo(session, user_id=user).as_of(
            profile_id=paper, item_version_ids=[uuid.uuid4()], at=at
        )
        == {}
    )
    stranger = await make_user(session)
    assert (
        await QualificationRepo(session, user_id=stranger).as_of(
            profile_id=paper,
            item_version_ids=[item["item_version_id"] for item in items],
            at=at,
        )
        == {}
    )


async def test_the_same_version_is_an_independent_decision_per_paper(
    session: AsyncSession,
) -> None:
    """One version, two papers following one source: two decisions, each paper's own."""
    user = await make_user(session)
    paper_a, source_a = await _paper(session, user_id=user)
    paper_b, _ = await _paper(session, user_id=user, source_id=source_a)
    _item_id, version_id = await _seed(
        session,
        user_id=user,
        source_id=source_a,
        external_id="entry-1",
        title="Harbour note 1",
        published_at=NOW,
    )
    await session.commit()
    edition_a = await _compose(session, paper_a)
    edition_b = await _compose(session, paper_b)

    repo = QualificationRepo(session, user_id=user)
    at = datetime.now(UTC) + timedelta(seconds=1)
    decision_a = (await repo.as_of(profile_id=paper_a, item_version_ids=[version_id], at=at))[
        version_id
    ]
    decision_b = (await repo.as_of(profile_id=paper_b, item_version_ids=[version_id], at=at))[
        version_id
    ]
    assert decision_a.qualification_id != decision_b.qualification_id
    assert decision_a.edition_id == edition_a
    assert decision_b.edition_id == edition_b
    assert decision_a.matches and decision_b.matches


async def test_recompose_cannot_inflate_decisions(session: AsyncSession) -> None:
    """Same instructions, later editions: each version keeps one decision and one fingerprint."""
    user = await make_user(session)
    paper, source_id = await _paper(session, user_id=user)
    _item_1, version_1 = await _seed(
        session,
        user_id=user,
        source_id=source_id,
        external_id="entry-1",
        title="Harbour note 1",
        published_at=NOW,
    )
    await session.commit()
    await _compose(session, paper)
    # Same pool, same instructions: the row already recorded must not be inserted again.
    await _compose(session, paper)

    _item_2, version_2 = await _seed(
        session,
        user_id=user,
        source_id=source_id,
        external_id="entry-2",
        title="Harbour note 2",
        published_at=NOW,
    )
    await session.commit()
    await _compose(session, paper)

    rows = await _rows(
        session,
        "SELECT item_version_id, evidence_key FROM qualifications"
        " WHERE user_id = :u AND profile_id = :p",
        u=user,
        p=paper,
    )
    stored = {row["item_version_id"]: row["evidence_key"] for row in rows}
    assert set(stored) == {version_1, version_2}
    assert stored[version_1] == stored[version_2]
    assert len(rows) == 2, "a retried evaluation under the same instructions added no decision"


async def test_changing_only_this_papers_instructions_mints_a_new_decision(
    session: AsyncSession,
) -> None:
    """Priority change in B: a new B decision under a new key; as-of then vs now; A never moves."""
    user = await make_user(session)
    paper_a, source_a = await _paper(session, user_id=user)
    paper_b, _ = await _paper(session, user_id=user, source_id=source_a)
    _item_id, version_id = await _seed(
        session,
        user_id=user,
        source_id=source_a,
        external_id="entry-1",
        title="Harbour note 1",
        published_at=NOW,
    )
    await session.commit()
    await _compose(session, paper_a)
    await _compose(session, paper_b)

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
    history = await repo.history(profile_id=paper_b, item_version_id=version_id)
    assert len(history) == 2
    first, second = history
    assert first.evidence_key != second.evidence_key
    assert first.qualification_id != second.qualification_id
    assert first.decided_at < second.decided_at

    # As-of asks what held at an instant: inclusive at the decision, unknown before the
    # first one, the first decision between the two, the latest at and after the second.
    def ids(decisions: dict[uuid.UUID, QualificationView]) -> uuid.UUID | None:
        decision = decisions.get(version_id)
        return None if decision is None else decision.qualification_id

    assert (
        ids(
            await repo.as_of(
                profile_id=paper_b,
                item_version_ids=[version_id],
                at=first.decided_at - timedelta(microseconds=1),
            )
        )
        is None
    )
    assert (
        ids(
            await repo.as_of(profile_id=paper_b, item_version_ids=[version_id], at=first.decided_at)
        )
        == first.qualification_id
    )
    assert (
        ids(
            await repo.as_of(
                profile_id=paper_b,
                item_version_ids=[version_id],
                at=second.decided_at - timedelta(microseconds=1),
            )
        )
        == first.qualification_id
    )
    assert (
        ids(
            await repo.as_of(
                profile_id=paper_b, item_version_ids=[version_id], at=second.decided_at
            )
        )
        == second.qualification_id
    )
    assert (
        ids(
            await repo.as_of(
                profile_id=paper_b,
                item_version_ids=[version_id],
                at=second.decided_at + timedelta(seconds=1),
            )
        )
        == second.qualification_id
    )

    # Paper A's evidence never moved: one decision under the first key.
    history_a = await repo.history(profile_id=paper_a, item_version_id=version_id)
    assert len(history_a) == 1
    assert history_a[0].evidence_key == first.evidence_key
    assert (
        ids(
            await repo.as_of(
                profile_id=paper_a, item_version_ids=[version_id], at=second.decided_at
            )
        )
        == history_a[0].qualification_id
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
        external_id="entry-1",
        title="Harbour note 1",
        published_at=NOW,
    )
    other_item, _other_version = await _seed(
        session,
        user_id=user,
        source_id=other_source,
        external_id="other-1",
        title="Other note 1",
        published_at=NOW,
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
            profile_id=paper,
            item_version_ids=[version_id],
            at=datetime.now(UTC) + timedelta(seconds=1),
        )
    )[version_id]
    await rejected(
        "INSERT INTO qualification_matches (user_id, qualification_id, rule_key, reason)"
        " VALUES (:u, :q, 'x:y', '{}'::jsonb)",
        {"u": stranger, "q": decision.qualification_id},
    )
