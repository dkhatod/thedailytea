from __future__ import annotations

import json
import uuid
from typing import ClassVar

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.account_erase import erase_account
from app.services.account_export import export_account
from tests.support import make_user

pytestmark = pytest.mark.slow

VALID_ERROR = {"code": "compose_failed", "category": "internal", "retryable": False}
VALID_REASON = {
    "kind": "composer",
    "code": "curated-failed",
    "params": {"stage": "compose", "error": "flow"},
}
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


async def _violates(session: AsyncSession, statement: str, params: dict) -> None:
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(text(statement), params)


async def _job(session: AsyncSession, user_id: uuid.UUID) -> int:
    job_id = await session.scalar(
        text("INSERT INTO jobs (kind, user_id) VALUES ('compose', :u) RETURNING id"),
        {"u": user_id},
    )
    assert job_id is not None
    return int(job_id)


async def _request(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    job_id: int,
    verb: str = "compose",
    resource_id: str = "paper-1",
    idempotency_key: str = "key-1",
    digest: str = DIGEST_A,
    status: int = 200,
    response: dict[str, object] | None = None,
) -> None:
    await session.execute(
        text(
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id)"
            " VALUES (:u, :verb, :res, :key, :digest, :status, CAST(:response AS jsonb), :job)"
        ),
        {
            "u": user_id,
            "verb": verb,
            "res": resource_id,
            "key": idempotency_key,
            "digest": digest,
            "status": status,
            "response": json.dumps(response or {"job_id": job_id}),
            "job": job_id,
        },
    )


def test_failure_error_builds_the_typed_job_error() -> None:
    from app.services.job_failures import error_payload, failure_error

    class Refusal(Exception):
        code = "curated-failed"
        reason: ClassVar[dict[str, object]] = {
            "kind": "composer",
            "code": "curated-failed",
            "params": {"stage": "compose"},
        }

    assert failure_error(Refusal()) == {
        "code": "curated-failed",
        "category": "internal",
        "retryable": False,
        "reason": {"kind": "composer", "code": "curated-failed", "params": {"stage": "compose"}},
    }
    assert error_payload("stale_running") == {
        "code": "stale_running",
        "category": "internal",
        "retryable": False,
    }
    assert error_payload({"code": "compose_failed", "category": "internal", "retryable": True}) == {
        "code": "compose_failed",
        "category": "internal",
        "retryable": True,
    }
    assert error_payload(None) is None


async def test_jobs_error_replaces_last_error_with_typed_jsonb(session: AsyncSession) -> None:
    columns = {
        row[0]: row[1]
        for row in await session.execute(
            text(
                "SELECT column_name, data_type FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'jobs'"
            )
        )
    }
    assert "last_error" not in columns
    assert columns["error"] == "jsonb"
    user = await make_user(session)
    job_id = await _job(session, user)
    await session.execute(
        text("UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id"),
        {"e": json.dumps(VALID_ERROR), "id": job_id},
    )
    with_reason = {**VALID_ERROR, "reason": VALID_REASON}
    await session.execute(
        text("UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id"),
        {"e": json.dumps(with_reason), "id": job_id},
    )
    for bad in (
        {"category": "internal", "retryable": False},
        {"code": "", "category": "internal", "retryable": False},
        {"code": "compose_failed", "category": "bogus", "retryable": False},
        {"code": "compose_failed", "category": "internal", "retryable": "no"},
        {"code": "compose_failed", "category": "internal", "retryable": False, "reason": "x"},
        {
            "code": "compose_failed",
            "category": "internal",
            "retryable": False,
            "reason": {"kind": "composer", "code": "x"},
        },
    ):
        await _violates(
            session,
            "UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id",
            {"e": json.dumps(bad), "id": job_id},
        )


async def test_jobs_keeps_identity_state_indexes_and_trigger(session: AsyncSession) -> None:
    unique = [
        row[0]
        for row in await session.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid = 'jobs'::regclass AND contype = 'u'"
            )
        )
    ]
    assert any("UNIQUE (id, user_id)" in definition for definition in unique)
    indexes = {
        row[0]
        for row in await session.execute(
            text(
                "SELECT indexname FROM pg_indexes"
                " WHERE schemaname = 'public' AND tablename = 'jobs'"
            )
        )
    }
    assert {
        "jobs_dedupe_active_uq",
        "jobs_pending_run_at_idx",
        "jobs_stale_running_idx",
        "jobs_user_id_idx",
    } <= indexes
    trigger = await session.scalar(
        text(
            "SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid"
            " WHERE c.relname = 'jobs' AND t.tgname = 'jobs_set_updated_at' AND NOT t.tgisinternal"
        )
    )
    assert trigger == 1
    state_check = await session.scalar(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
            " WHERE conrelid = 'jobs'::regclass AND conname = 'jobs_state_check'"
        )
    )
    assert "cancelled" in state_check


async def test_job_requests_catalog_pk_index_and_fk(session: AsyncSession) -> None:
    expected = {
        "user_id": ("uuid", None),
        "verb": ("text", None),
        "resource_id": ("text", None),
        "idempotency_key": ("text", None),
        "request_digest": ("character", 64),
        "response_status": ("integer", None),
        "response": ("jsonb", None),
        "job_id": ("bigint", None),
        "created_at": ("timestamp with time zone", None),
        "expires_at": ("timestamp with time zone", None),
    }
    rows = await session.execute(
        text(
            "SELECT column_name, data_type, character_maximum_length"
            " FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = 'job_requests'"
        )
    )
    live = {row[0]: (row[1], row[2]) for row in rows}
    assert set(live) == set(expected)
    for name, shape in expected.items():
        assert live[name] == shape, name
    pk = await session.scalar(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
            " WHERE conrelid = 'job_requests'::regclass AND contype = 'p'"
        )
    )
    assert pk == "PRIMARY KEY (user_id, verb, resource_id, idempotency_key)"
    fk = (
        await session.execute(
            text(
                "SELECT conname, confdeltype, pg_get_constraintdef(oid)"
                " FROM pg_constraint WHERE conrelid = 'job_requests'::regclass AND contype = 'f'"
            )
        )
    ).one()
    assert fk[0] == "job_requests_job_id_user_fkey"
    assert fk[1] == "c"
    assert "FOREIGN KEY (job_id, user_id) REFERENCES jobs(id, user_id) ON DELETE CASCADE" in fk[2]
    indexdefs = [
        row[0]
        for row in await session.execute(
            text(
                "SELECT indexdef FROM pg_indexes"
                " WHERE schemaname = 'public' AND tablename = 'job_requests'"
            )
        )
    ]
    assert any("ON public.job_requests USING btree (user_id, job_id)" in d for d in indexdefs)
    assert not any("(user_id, job_id)" in d and "UNIQUE" in d for d in indexdefs)


async def test_job_requests_replay_pk_status_fk_cascade_and_expiry(
    session: AsyncSession,
) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    alice_job = await _job(session, alice)
    bob_job = await _job(session, bob)
    await _request(session, user_id=alice, job_id=alice_job)
    row = (
        await session.execute(
            text(
                "SELECT expires_at - created_at AS ttl, length(request_digest::text) AS digest_len"
                " FROM job_requests WHERE user_id = :u AND idempotency_key = 'key-1'"
            ),
            {"u": alice},
        )
    ).one()
    assert row[0].total_seconds() == 24 * 60 * 60
    assert row[1] == 64
    await _violates(
        session,
        "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
        " request_digest, response_status, response, job_id)"
        " VALUES (:u, 'compose', 'paper-1', 'key-1', :d, 200, '{}'::jsonb, :j)",
        {"u": alice, "d": DIGEST_B, "j": alice_job},
    )
    await _request(
        session, user_id=alice, job_id=alice_job, idempotency_key="key-2", digest=DIGEST_B
    )
    await _request(
        session, user_id=alice, job_id=alice_job, verb="refresh", idempotency_key="key-1"
    )
    await _request(session, user_id=bob, job_id=bob_job, idempotency_key="key-1", status=299)
    for status in (199, 300):
        await _violates(
            session,
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id)"
            " VALUES (:u, 'compose', 'paper-x', :k, :d, :s, '{}'::jsonb, :j)",
            {
                "u": alice,
                "k": f"bad-{status}",
                "d": DIGEST_B,
                "s": status,
                "j": alice_job,
            },
        )
    await _violates(
        session,
        "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
        " request_digest, response_status, response, job_id)"
        " VALUES (:u, 'compose', 'paper-x', 'cross', :d, 200, '{}'::jsonb, :j)",
        {"u": bob, "d": DIGEST_B, "j": alice_job},
    )
    await _violates(
        session,
        "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
        " request_digest, response_status, response, job_id)"
        " VALUES (:u, 'compose', 'paper-x', 'missing', :d, 200, '{}'::jsonb, :j)",
        {"u": alice, "d": DIGEST_B, "j": 999999999},
    )
    await session.execute(text("DELETE FROM jobs WHERE id = :id"), {"id": alice_job})
    remaining = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": alice}
    )
    assert remaining == 0
    bob_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": bob}
    )
    assert bob_rows == 1


async def test_publication_requests_unchanged(session: AsyncSession) -> None:
    columns = [
        row[0]
        for row in await session.execute(
            text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'publication_requests'"
                " ORDER BY ordinal_position"
            )
        )
    ]
    assert columns == ["user_id", "paper_id", "request_key", "edition_id", "created_at"]


async def test_erase_and_export_cover_job_requests(session: AsyncSession) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    alice_job = await _job(session, alice)
    bob_job = await _job(session, bob)
    await _request(session, user_id=alice, job_id=alice_job)
    await _request(session, user_id=bob, job_id=bob_job)
    packet = (await export_account(session, user_id=alice))["packet"]
    assert [row["idempotency_key"] for row in packet["job_requests"]] == ["key-1"]
    assert packet["job_requests"][0]["job_id"] == alice_job
    counts = await erase_account(session, user_id=alice)
    assert counts["job_requests"] == 1
    assert counts["jobs"] == 1
    alice_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": alice}
    )
    bob_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": bob}
    )
    assert alice_rows == 0
    assert bob_rows == 1
