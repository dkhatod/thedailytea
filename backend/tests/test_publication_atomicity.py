"""Publication atomicity witnesses on disposable Postgres and fault injection.

The publication captures its owned inputs in a short read, computes plans and wire
bytes outside the paper lock, rechecks decision inputs and the worker lease under the
lock, and inserts the whole bundle atomically or retries stale work.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.repositories.edition_writes import EditionWriteRepo
from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.plan_wire import EditionPlanWireRepo
from app.services import curated_compose
from app.services.compose import ComposeService
from app.services.compose_publication import PublicationLeaseLost, PublicationStale
from app.services.job_claims import claim_batch
from app.services.job_enqueue import enqueue
from app.services.jobs import COMPOSE
from app.services.worker_helpers import queue_ingest
from app.worker import _Job, _run_compose
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.db_server import db_url
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401 - autouse fixture
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
NY = {
    "schema": 1,
    "days": [1, 2, 3, 4, 5, 6, 7],
    "time": "07:00",
    "timezone": "America/New_York",
}


def _payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": NOW.isoformat(),
        "body": [
            {"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."},
            {"kind": "paragraph", "text": "Tickets stay the same. " * 40},
        ],
    }


async def _paper(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    items: int = 3,
    schedule: dict | None = None,
    desk: str | None = None,
) -> uuid.UUID:
    profile = await seed_profile(session, user_id=user_id, schedule=schedule or NY)
    source = await seed_source(session, user_id=user_id, alias="alpha")
    await session.execute(text("UPDATE sources SET plugin_id = 'rss' WHERE id = :s"), {"s": source})
    await link_source(session, user_id=user_id, profile_id=profile, source_id=source, alias="alpha")
    if desk is not None:
        await session.execute(
            text("UPDATE paper_sources SET section_key = :d WHERE paper_id = :p AND user_id = :u"),
            {"d": desk, "p": profile, "u": user_id},
        )
    for index in range(items):
        title = f"Harbour note {index + 1}"
        await seed_item(
            session,
            user_id=user_id,
            source_id=source,
            external_id=f"entry-{index + 1}",
            title=title,
            url=f"https://example.test/entry-{index + 1}",
            published_at=NOW,
            payload=_payload(title),
        )
    await session.flush()
    return profile


async def _counts(database: Database, user_id: uuid.UUID) -> dict[str, int]:
    async with database.session_factory() as check:
        queries = {
            "editions": "SELECT count(*) FROM editions WHERE user_id = :u",
            "edition_page_plans": "SELECT count(*) FROM edition_page_plans WHERE user_id = :u",
            "edition_plan_wire": "SELECT count(*) FROM edition_plan_wire WHERE user_id = :u",
            "edition_items": "SELECT count(*) FROM edition_items WHERE user_id = :u",
            "edition_cuts": "SELECT count(*) FROM edition_cuts WHERE user_id = :u",
            "qualifications": "SELECT count(*) FROM qualifications WHERE user_id = :u",
            "publication_requests": (
                "SELECT count(*) FROM publication_requests WHERE user_id = :u"
            ),
        }
        out = {
            table: int(await check.scalar(text(query), {"u": user_id}))
            for table, query in queries.items()
        }
        out["jobs"] = int(
            await check.scalar(
                text("SELECT count(*) FROM jobs WHERE user_id = :u"),
                {"u": user_id},
            )
        )
        return out


async def _edition_rows(database: Database, paper: uuid.UUID) -> list[dict]:
    async with database.session_factory() as check:
        rows = await check.execute(
            text(
                "SELECT number, local_date, source_snapshot, composition_plan"
                " FROM editions WHERE paper_id = :p ORDER BY number"
            ),
            {"p": paper},
        )
        return [dict(row) for row in rows.mappings()]


@pytest.mark.parametrize(
    "point",
    ["page_plans", "wire", "items", "qualifications", "request", "enqueue"],
)
async def test_failure_between_writes_leaves_no_partial_publication(
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    point: str,
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    sink = {
        "page_plans": (EditionPagePlanRepo, "add"),
        "wire": (EditionPlanWireRepo, "add_wire"),
        "items": (EditionWriteRepo, "add_items"),
        "qualifications": (EditionWriteRepo, "record_qualifications"),
        "request": (EditionWriteRepo, "record_publication"),
    }

    if point in sink:
        owner, name = sink[point]
        original = getattr(owner, name)

        async def failing(*args: object, **kwargs: object) -> None:
            await original(*args, **kwargs)
            raise RuntimeError("injected between writes")

        monkeypatch.setattr(owner, name, failing)
        on_publish = None
    else:

        async def failing_publish(publish_session: AsyncSession) -> None:
            await queue_ingest(publish_session, now=NOW, user_id=user, profile_id=paper)
            raise RuntimeError("injected after enqueue")

        on_publish = failing_publish

    extra: dict[str, Any] = {"on_publish": on_publish} if on_publish is not None else {}
    async with database.session_factory() as s:
        with pytest.raises(RuntimeError):
            await ComposeService(s).compose(
                paper,
                now=NOW,
                trigger="manual",
                request_key="job:fault",
                **extra,
            )
        await s.rollback()

    counts = await _counts(database, user)
    assert all(value == 0 for value in counts.values()), counts


async def test_planning_hook_and_network_sentinel_run_without_an_open_transaction(
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    events: list[tuple[str, bool]] = []
    original = curated_compose.compose_plans

    async with database.session_factory() as s:

        def sentinel(**kwargs: Any) -> Any:
            events.append(("plans", s.in_transaction()))
            return original(**kwargs)

        monkeypatch.setattr(curated_compose, "compose_plans", sentinel)

        async def after_plan(_composed: Any) -> None:
            events.append(("hook", s.in_transaction()))
            events.append(("network", s.in_transaction()))

        await ComposeService(s).compose(
            paper,
            now=NOW,
            trigger="manual",
            after_plan=after_plan,
        )
        await s.commit()

    assert events == [("plans", False), ("hook", False), ("network", False)]


async def test_changed_source_config_during_plan_discards_stale_and_retries(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    calls: list[int] = []

    async with database.session_factory() as s:

        async def after_plan(composed: Any) -> None:
            calls.append(composed.number)
            if len(calls) == 1:
                await s.execute(
                    text(
                        "UPDATE paper_sources SET priority = 5 WHERE paper_id = :p AND user_id = :u"
                    ),
                    {"p": paper, "u": user},
                )

        await ComposeService(s).compose(
            paper,
            now=NOW,
            trigger="manual",
            after_plan=after_plan,
        )
        await s.commit()

    assert calls == [1, 1]
    rows = await _edition_rows(database, paper)
    assert len(rows) == 1
    assert rows[0]["source_snapshot"]["alpha"]["priority"] == 5


async def test_changed_section_during_plan_discards_stale_and_retries(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user, desk="local")
    await session.commit()
    calls: list[int] = []

    async with database.session_factory() as s:

        async def after_plan(composed: Any) -> None:
            calls.append(composed.number)
            if len(calls) == 1:
                await s.execute(
                    text(
                        "INSERT INTO paper_sections"
                        " (paper_id, user_id, section_key, room, hidden)"
                        " VALUES (:p, :u, 'local', 'more', false)"
                        " ON CONFLICT (paper_id, section_key) DO UPDATE SET room = 'more'"
                    ),
                    {"p": paper, "u": user},
                )

        await ComposeService(s).compose(
            paper,
            now=NOW,
            trigger="manual",
            after_plan=after_plan,
        )
        await s.commit()

    assert calls == [1, 1]
    rows = await _edition_rows(database, paper)
    assert len(rows) == 1


async def test_changed_zone_during_plan_recomputes_the_manual_day(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user, schedule=NY)
    await session.commit()
    now = datetime(2026, 10, 13, 20, 0, tzinfo=UTC)
    calls: list[int] = []

    async with database.session_factory() as s:

        async def after_plan(composed: Any) -> None:
            calls.append(composed.number)
            if len(calls) == 1:
                tokyo = json.dumps({**NY, "timezone": "Asia/Tokyo"})
                await s.execute(
                    text(
                        "UPDATE papers SET schedule = CAST(:s AS jsonb)"
                        " WHERE id = :p AND user_id = :u"
                    ),
                    {"s": tokyo, "p": paper, "u": user},
                )

        await ComposeService(s).compose(
            paper,
            now=now,
            trigger="manual",
            after_plan=after_plan,
        )
        await s.commit()

    assert calls == [1, 1]
    rows = await _edition_rows(database, paper)
    assert [row["local_date"] for row in rows] == [date(2026, 10, 14)]


async def test_stale_inputs_exhausted_retries_raise_a_typed_reason(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    attempts: list[int] = []

    async with database.session_factory() as s:

        async def after_plan(_composed: Any) -> None:
            attempts.append(1)
            await s.execute(
                text(
                    "UPDATE paper_sources SET priority = CASE WHEN priority = 5 THEN 4 ELSE 5 END"
                    " WHERE paper_id = :p AND user_id = :u"
                ),
                {"p": paper, "u": user},
            )

        with pytest.raises(PublicationStale) as raised:
            await ComposeService(s).compose(
                paper,
                now=NOW,
                trigger="manual",
                after_plan=after_plan,
            )
        await s.rollback()

    assert attempts == [1, 1, 1]
    assert raised.value.reason == {
        "kind": "publication",
        "code": "stale_inputs",
        "params": {"attempts": 3},
    }
    counts = await _counts(database, user)
    assert all(value == 0 for value in counts.values()), counts


async def test_lost_lease_refuses_publication_with_a_typed_reason(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    async with database.session_factory() as s:
        job_id = await enqueue(
            s,
            kind=COMPOSE,
            user_id=user,
            profile_id=paper,
            slot="manual",
            run_at=NOW,
            payload={"trigger": "manual"},
        )
        claims = await claim_batch(s, worker="w-old", now=NOW, limit=1, per_user_limit=1)
        assert len(claims) == 1
        claim = claims[0]
        await s.execute(
            text("UPDATE jobs SET locked_by = 'w-new', attempts = attempts + 1 WHERE id = :id"),
            {"id": job_id},
        )
        await s.commit()
    async with database.session_factory() as s:
        with pytest.raises(PublicationLeaseLost) as raised:
            await ComposeService(s).compose(
                paper,
                user_id=user,
                now=NOW,
                trigger="manual",
                request_key=f"job:{job_id}",
                fence=(job_id, "w-old", claim.attempt),
            )
        await s.rollback()

    assert raised.value.reason == {
        "kind": "publication",
        "code": "lease_lost",
        "params": {},
    }
    assert await _edition_rows(database, paper) == []


async def test_lost_worker_lease_cannot_publish_a_stale_edition(
    session: AsyncSession,
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    async with database.session_factory() as s:
        job_id = await enqueue(
            s,
            kind=COMPOSE,
            user_id=user,
            profile_id=paper,
            slot="manual",
            run_at=NOW,
            payload={"trigger": "manual"},
        )
        claims = await claim_batch(s, worker="w-old", now=NOW, limit=1, per_user_limit=1)
        assert len(claims) == 1
        claim = claims[0]
        await s.commit()
    original = curated_compose.compose_plans
    changed = False
    engine = create_engine(db_url())

    def mutate_first(**kwargs: Any) -> Any:
        nonlocal changed
        if not changed:
            changed = True
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE jobs SET locked_by = 'w-new', locked_at = :now,"
                        " attempts = attempts + 1 WHERE id = :id"
                    ),
                    {"now": NOW, "id": job_id},
                )
        return original(**kwargs)

    monkeypatch.setattr(curated_compose, "compose_plans", mutate_first)
    async with database.session_factory() as s:
        job = _Job(job_id, COMPOSE, paper, "manual", None)
        await _run_compose(
            database.session_factory,
            s,
            job,
            user,
            "w-old",
            NOW,
            None,
            None,
            timedelta(),
            None,
            claim.attempt,
        )
        await s.commit()

    engine.dispose()
    rows = await _edition_rows(database, paper)
    assert rows == []


async def test_competing_publishers_with_different_keys_get_sequential_numbers(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()

    async def publish(key: str) -> uuid.UUID:
        async with database.session_factory() as s:
            edition = await ComposeService(s).compose(
                paper,
                now=NOW,
                trigger="manual",
                request_key=key,
            )
            await s.commit()
            return edition

    first, second = await asyncio.gather(publish("job:a"), publish("job:b"))
    assert first != second
    rows = await _edition_rows(database, paper)
    assert [row["number"] for row in rows] == [1, 2]
    async with database.session_factory() as check:
        bound = await check.execute(
            text(
                "SELECT request_key, edition_id FROM publication_requests"
                " WHERE user_id = :u AND paper_id = :p ORDER BY request_key"
            ),
            {"u": user, "p": paper},
        )
        assert [(r["request_key"], r["edition_id"]) for r in bound.mappings()] == [
            ("job:a", first),
            ("job:b", second),
        ]


async def test_post_commit_rerun_of_same_job_is_one_edition(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    calls: list[int] = []

    async with database.session_factory() as s:

        async def hook(_composed: Any) -> None:
            calls.append(1)

        first = await ComposeService(s).compose(
            paper,
            now=NOW,
            trigger="manual",
            request_key="job:42",
            after_plan=hook,
        )
        await s.commit()
        second = await ComposeService(s).compose(
            paper,
            now=NOW + timedelta(minutes=20),
            trigger="manual",
            request_key="job:42",
            after_plan=hook,
        )
        await s.commit()

    assert first == second
    assert calls == [1]
    rows = await _edition_rows(database, paper)
    assert len(rows) == 1


async def test_enqueue_and_domain_write_commit_or_roll_back_together(
    session: AsyncSession, database: Database
) -> None:
    user = await make_user(session)
    paper = await _paper(session, user_id=user)
    await session.commit()
    visible: list[int] = []

    async with database.session_factory() as s:

        async def publish_and_peek(publish_session: AsyncSession) -> None:
            await queue_ingest(publish_session, now=NOW, user_id=user, profile_id=paper)
            async with database.session_factory() as outside:
                visible.append(
                    int(
                        await outside.scalar(
                            text(
                                "SELECT count(*) FROM jobs WHERE user_id = :u AND kind = 'ingest'"
                            ),
                            {"u": user},
                        )
                    )
                )

        edition = await ComposeService(s).compose(
            paper,
            now=NOW,
            trigger="manual",
            request_key="job:9",
            on_publish=publish_and_peek,
        )
        await s.commit()

    assert visible == [0]
    counts = await _counts(database, user)
    assert counts["editions"] == 1
    assert counts["jobs"] == 1
    async with database.session_factory() as check:
        assert (
            await check.scalar(
                text(
                    "SELECT edition_id FROM publication_requests"
                    " WHERE user_id = :u AND paper_id = :p AND request_key = 'job:9'"
                ),
                {"u": user, "p": paper},
            )
            == edition
        )

    async with database.session_factory() as s:

        async def fail_after_enqueue(publish_session: AsyncSession) -> None:
            await queue_ingest(publish_session, now=NOW, user_id=user, profile_id=paper)
            raise RuntimeError("refused after enqueue")

        with pytest.raises(RuntimeError):
            await ComposeService(s).compose(
                paper,
                now=NOW,
                trigger="manual",
                request_key="job:10",
                on_publish=fail_after_enqueue,
            )
        await s.rollback()

    counts = await _counts(database, user)
    assert counts["editions"] == 1
    assert counts["jobs"] == 1


async def test_foreign_user_cannot_compose_or_allocate_the_paper(
    session: AsyncSession, database: Database
) -> None:
    owner = await make_user(session)
    stranger = await make_user(session)
    paper = await _paper(session, user_id=owner)
    await session.commit()
    async with database.session_factory() as s:
        with pytest.raises(KeyError):
            await ComposeService(s).compose(
                paper,
                user_id=stranger,
                now=NOW,
                trigger="manual",
                request_key="job:foreign",
            )
        await s.rollback()
    async with database.session_factory() as check:
        assert (
            await check.scalar(
                text("SELECT count(*) FROM editions WHERE paper_id = :p"), {"p": paper}
            )
            == 0
        )
        assert (
            await check.scalar(
                text("SELECT count(*) FROM publication_requests WHERE paper_id = :p"), {"p": paper}
            )
            == 0
        )
