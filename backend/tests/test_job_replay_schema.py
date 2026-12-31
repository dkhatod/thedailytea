from __future__ import annotations

import json
import uuid
from pathlib import Path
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
        "category": "validation",
        "retryable": False,
        "reason": {"kind": "composer", "code": "curated-failed", "params": {"stage": "compose"}},
    }
    assert error_payload("stale_running") == {
        "code": "stale_running",
        "category": "dependency",
        "retryable": True,
    }
    assert error_payload({"code": "compose_failed", "category": "internal", "retryable": True}) == {
        "code": "compose_failed",
        "category": "internal",
        "retryable": False,
    }
    assert error_payload(None) is None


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
    resource_id: uuid.UUID | None = None,
    idempotency_key: str = "key-1",
    digest: str = DIGEST_A,
    status: int = 200,
    response: object = None,
) -> None:
    await session.execute(
        text(
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id, expires_at)"
            " VALUES (:u, :verb, :res, :key, :digest, :status, CAST(:response AS jsonb),"
            " :job, now() + interval '24 hours')"
        ),
        {
            "u": user_id,
            "verb": verb,
            "res": resource_id or uuid.uuid4(),
            "key": idempotency_key,
            "digest": digest,
            "status": status,
            "response": json.dumps({"job_id": job_id} if response is None else response),
            "job": job_id,
        },
    )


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
    for payload in (VALID_ERROR, {**VALID_ERROR, "reason": VALID_REASON}):
        await session.execute(
            text("UPDATE jobs SET error = CAST(:e AS jsonb) WHERE id = :id"),
            {"e": json.dumps(payload), "id": job_id},
        )
    for bad in (
        {"category": "internal", "retryable": False},
        {"code": "compose_failed", "retryable": False},
        {"code": "compose_failed", "category": "internal"},
        ["compose_failed", "internal", False],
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


async def test_job_requests_catalog_pk_index_checks_and_fk(session: AsyncSession) -> None:
    expected = {
        "user_id": ("uuid", None),
        "verb": ("text", None),
        "resource_id": ("uuid", None),
        "idempotency_key": ("text", None),
        "request_digest": ("text", None),
        "response_status": ("smallint", None),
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
    assert fk[0] == "job_requests_user_id_job_id_fkey"
    assert fk[1] == "c"
    assert "FOREIGN KEY (user_id, job_id) REFERENCES jobs(user_id, id) ON DELETE CASCADE" in fk[2]
    checks = {
        row[0]
        for row in await session.execute(
            text(
                "SELECT conname FROM pg_constraint"
                " WHERE conrelid = 'job_requests'::regclass AND contype = 'c'"
            )
        )
    }
    assert {
        "job_requests_verb_check",
        "job_requests_idempotency_key_check",
        "job_requests_request_digest_check",
        "job_requests_response_status_check",
        "job_requests_response_check",
        "job_requests_expires_check",
    } <= checks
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


async def test_job_requests_replay_pk_checks_fk_cascade_and_expiry(
    session: AsyncSession,
) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    alice_job = await _job(session, alice)
    bob_job = await _job(session, bob)
    resource = uuid.uuid4()
    await _request(session, user_id=alice, job_id=alice_job, resource_id=resource)
    row = (
        await session.execute(
            text(
                "SELECT expires_at - created_at, request_digest"
                " FROM job_requests WHERE user_id = :u AND idempotency_key = 'key-1'"
            ),
            {"u": alice},
        )
    ).one()
    assert row[0].total_seconds() == 24 * 60 * 60
    assert row[1] == DIGEST_A
    await _violates(
        session,
        "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
        " request_digest, response_status, response, job_id, expires_at)"
        " VALUES (:u, 'compose', :res, 'key-1', :d, 200, '{}'::jsonb, :j,"
        " now() + interval '24 hours')",
        {"u": alice, "res": resource, "d": DIGEST_B, "j": alice_job},
    )
    await _request(
        session,
        user_id=alice,
        job_id=alice_job,
        resource_id=resource,
        idempotency_key="key-2",
        digest=DIGEST_B,
    )
    await _request(
        session,
        user_id=alice,
        job_id=alice_job,
        resource_id=resource,
        verb="refresh",
        idempotency_key="key-1",
    )
    await _request(
        session,
        user_id=alice,
        job_id=alice_job,
        resource_id=uuid.uuid4(),
        idempotency_key="key-1",
    )
    await _request(
        session,
        user_id=bob,
        job_id=bob_job,
        resource_id=resource,
        idempotency_key="key-1",
        status=299,
    )
    for bad in (
        {
            "u": alice,
            "res": resource,
            "k": "bad-status",
            "d": DIGEST_B,
            "s": 199,
            "r": "{}",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "bad-status",
            "d": DIGEST_B,
            "s": 300,
            "r": "{}",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "",
            "d": DIGEST_B,
            "s": 200,
            "r": "{}",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "x" * 129,
            "d": DIGEST_B,
            "s": 200,
            "r": "{}",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "bad-digest",
            "d": "A" * 64,
            "s": 200,
            "r": "{}",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "bad-digest",
            "d": "a" * 63,
            "s": 200,
            "r": "{}",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "bad-response",
            "d": DIGEST_B,
            "s": 200,
            "r": "[]",
            "e": "2999-01-01T00:00:00Z",
        },
        {
            "u": alice,
            "res": resource,
            "k": "bad-expiry",
            "d": DIGEST_B,
            "s": 200,
            "r": "{}",
            "e": "1970-01-01T00:00:00Z",
        },
    ):
        await _violates(
            session,
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id, expires_at)"
            " VALUES (:u, 'compose', :res, :k, :d, :s, CAST(:r AS jsonb),"
            " :j, CAST(:e AS timestamptz))",
            {**bad, "j": alice_job},
        )
    await _violates(
        session,
        "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
        " request_digest, response_status, response, job_id, expires_at)"
        " VALUES (:u, 'compose', :res, 'cross', :d, 200, '{}'::jsonb, :j,"
        " now() + interval '24 hours')",
        {"u": bob, "res": resource, "d": DIGEST_B, "j": alice_job},
    )
    await _violates(
        session,
        "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
        " request_digest, response_status, response, job_id, expires_at)"
        " VALUES (:u, 'compose', :res, 'missing', :d, 200, '{}'::jsonb, :j,"
        " now() + interval '24 hours')",
        {"u": alice, "res": resource, "d": DIGEST_B, "j": 999999999},
    )
    await session.execute(text("DELETE FROM jobs WHERE id = :id"), {"id": alice_job})
    alice_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": alice}
    )
    bob_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": bob}
    )
    assert alice_rows == 0 and bob_rows == 1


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


async def test_erase_covers_job_requests_and_export_omits_replay_records(
    session: AsyncSession, tmp_path: Path
) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    alice_job = await _job(session, alice)
    bob_job = await _job(session, bob)
    await _request(session, user_id=alice, job_id=alice_job, idempotency_key="secret-key")
    await _request(session, user_id=bob, job_id=bob_job, idempotency_key="secret-key")
    exported = await export_account(session, user_id=alice)
    assert "job_requests" not in exported["packet"]
    raw = json.dumps(exported, default=str)
    assert DIGEST_A not in raw and "secret-key" not in raw
    counts = await erase_account(
        session, user_id=alice, tombstone_path=tmp_path / "erasure-tombstones.jsonl"
    )
    assert counts["job_requests"] == 1
    assert counts["jobs"] == 1
    alice_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": alice}
    )
    bob_rows = await session.scalar(
        text("SELECT count(*) FROM job_requests WHERE user_id = :u"), {"u": bob}
    )
    assert alice_rows == 0 and bob_rows == 1
