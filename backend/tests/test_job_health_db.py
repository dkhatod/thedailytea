from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db import Database
from app.services.job_failures import error_json
from tests.compose_fixtures import seed_profile
from tests.fixtures_db import _no_committed_row_leaks  # noqa: F401
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2030, 1, 13, 12, 0, tzinfo=UTC)


def _merged(base: dict[str, int], delta: dict[str, int]) -> dict[str, int]:
    result = dict(base)
    for key, count in delta.items():
        result[key] = result.get(key, 0) + count
    return result


async def _insert_job(
    session: AsyncSession,
    *,
    user_id,
    profile_id,
    kind: str,
    state: str,
    created_at: datetime,
    updated_at: datetime | None = None,
    run_at: datetime | None = None,
    locked_at: datetime | None = None,
    error: str | None = None,
    raw_error: str | None = None,
    payload_extra: dict[str, object] | None = None,
) -> int:
    payload: dict[str, object] = {"profile_id": str(profile_id), "trigger": "manual"}
    if payload_extra:
        payload.update(payload_extra)
    row = await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, user_id, dedupe_key, run_at, created_at,"
            " updated_at, locked_by, locked_at, error, attempts, max_attempts)"
            " VALUES (:kind, CAST(:payload AS jsonb), :state, :u, :dedupe, :run_at,"
            " :created_at, :updated_at, :worker, :locked_at, CAST(:error AS jsonb), 1, 5)"
            " RETURNING id"
        ),
        {
            "kind": kind,
            "payload": json.dumps(payload),
            "state": state,
            "u": user_id,
            "dedupe": f"health:{user_id}:{kind}:{state}:{created_at.isoformat()}",
            "run_at": run_at or created_at,
            "created_at": created_at,
            "updated_at": updated_at or created_at,
            "worker": "worker-a" if state == "running" else None,
            "locked_at": locked_at,
            "error": raw_error if raw_error is not None else (error_json(error) if error else None),
        },
    )
    return int(row.scalar_one())


async def test_job_queue_health_reports_bounded_safe_snapshot(
    database: Database, session: AsyncSession
) -> None:
    from app.services.worker_health import job_queue_health

    user = await make_user(session)
    profile = await seed_profile(session, user_id=user)
    baseline = await job_queue_health(session, now=NOW, stale_after=timedelta(minutes=10))
    await session.execute(
        text(
            "INSERT INTO worker_heartbeat (worker_id, last_beat_at, info)"
            " VALUES ('worker-a', :t, '{}'::jsonb)"
            " ON CONFLICT (worker_id) DO UPDATE SET last_beat_at = EXCLUDED.last_beat_at"
        ),
        {"t": NOW - timedelta(seconds=10)},
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="pending",
        created_at=NOW - timedelta(seconds=120),
        payload_extra={"secret": "SECRET_ITEM_CONTENT"},
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="ingest",
        state="pending",
        created_at=NOW - timedelta(seconds=30),
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="running",
        created_at=NOW - timedelta(minutes=1),
        locked_at=NOW - timedelta(seconds=20),
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="running",
        created_at=NOW - timedelta(minutes=30),
        locked_at=NOW - timedelta(minutes=20),
    )
    failed = await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="failed",
        created_at=NOW - timedelta(hours=2),
        updated_at=NOW - timedelta(hours=2),
        error="compose_failed",
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="dead",
        created_at=NOW - timedelta(hours=3),
        updated_at=NOW - timedelta(hours=3),
        error="stale_running",
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="failed",
        created_at=NOW - timedelta(hours=30),
        updated_at=NOW - timedelta(hours=30),
        error="compose_failed",
    )
    await _insert_job(
        session,
        user_id=user,
        profile_id=profile,
        kind="compose",
        state="failed",
        created_at=NOW - timedelta(hours=1),
        updated_at=NOW - timedelta(hours=1),
        raw_error='{"code":"SECRET_CODE","category":"internal","retryable":false}',
    )
    await session.execute(
        text(
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id, created_at, expires_at)"
            " VALUES (:u, 'compose', :res, 'expired', :d, 202, CAST(:r AS jsonb), :job,"
            " :created, :expired),"
            " (:u, 'compose', :res, 'active', :d, 202, CAST(:r AS jsonb), :job,"
            " :created, :active)"
        ),
        {
            "u": user,
            "res": profile,
            "d": "a" * 64,
            "r": json.dumps({"job_id": failed}),
            "job": failed,
            "created": NOW - timedelta(hours=25),
            "expired": NOW - timedelta(hours=1),
            "active": NOW + timedelta(hours=23),
        },
    )
    await session.commit()
    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", capture)
    try:
        health = await job_queue_health(session, now=NOW, stale_after=timedelta(minutes=10))
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", capture)

    assert health.as_of == NOW
    assert health.worker_alive is True
    assert health.worker_last_beat_at == NOW - timedelta(seconds=10)
    assert health.pending_by_kind == _merged(baseline.pending_by_kind, {"compose": 1, "ingest": 1})
    assert health.running_by_kind == _merged(baseline.running_by_kind, {"compose": 2})
    assert health.oldest_pending_age_seconds is not None
    assert health.oldest_pending_age_seconds >= 120.0
    assert health.stale_running == baseline.stale_running + 1
    assert health.failed_24h_by_code == _merged(
        baseline.failed_24h_by_code, {"other": 1, "compose_failed": 1}
    )
    assert health.dead_24h_by_code == _merged(baseline.dead_24h_by_code, {"stale_running": 1})
    assert health.expired_job_requests == baseline.expired_job_requests + 1
    assert len(statements) <= 6
    rendered = json.dumps(asdict(health), default=str)
    assert "SECRET_ITEM_CONTENT" not in rendered
    assert "SECRET_CODE" not in rendered


async def test_job_queue_health_query_count_is_independent_of_row_count(
    database: Database, session: AsyncSession
) -> None:
    from app.services.worker_health import job_queue_health

    user = await make_user(session)
    await seed_profile(session, user_id=user)
    await session.execute(
        text(
            "INSERT INTO jobs (kind, payload, state, user_id, created_at, updated_at)"
            " SELECT 'compose', '{}'::jsonb, 'pending', :u,"
            " :created - (n || ' seconds')::interval, :created - (n || ' seconds')::interval"
            " FROM generate_series(1, 50) AS n"
        ),
        {"u": user, "created": NOW},
    )
    await session.commit()
    statements: list[str] = []

    def capture(conn, cursor, statement, parameters, context, executemany) -> None:
        statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", capture)
    try:
        async with database.session_factory() as fresh:
            health = await job_queue_health(fresh, now=NOW)
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", capture)
    assert health.pending_by_kind["compose"] >= 50
    assert len(statements) <= 6


async def test_ops_jobs_health_prints_the_snapshot(
    database: Database,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import ops, ops_jobs
    from tests.test_main import make_settings

    class Engine:
        dispose = AsyncMock()

    assert ops._argparser().parse_args(["jobs", "health"]).command == "jobs"
    code = await ops_jobs.jobs_health(
        make_settings(),
        lambda settings: (cast(AsyncEngine, Engine()), database.session_factory),
    )
    assert code == 0
    body = json.loads(capsys.readouterr().out)
    assert {"as_of", "worker_alive", "pending_by_kind", "expired_job_requests"} <= set(body)
