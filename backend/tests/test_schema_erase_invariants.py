from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.account_erase import erase_account, erase_disclosure
from tests.support import make_user
from tests.test_schema_invariants import REASONS, _cut, _seed

pytestmark = pytest.mark.slow


async def test_ordered_account_erase_removes_owned_rows_and_keeps_other_account(
    session: AsyncSession,
) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    a = await _seed(session, alice)
    b = await _seed(session, bob)
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons)"
            " VALUES (:e, :u, 'read', 0, :v, CAST(:r AS jsonb))"
        ),
        {"e": a["edition_id"], "u": alice, "v": a["version_id"], "r": REASONS},
    )
    await _cut(session, edition_id=a["edition_id"], user_id=alice, version_id=a["version_id"])
    await session.execute(
        text(
            "INSERT INTO publication_requests (user_id, paper_id, request_key, edition_id)"
            " VALUES (:u, :p, 'k', :e)"
        ),
        {"u": alice, "p": a["paper_id"], "e": a["edition_id"]},
    )
    alice_job = await session.scalar(
        text("INSERT INTO jobs (kind, user_id) VALUES ('compose', :u) RETURNING id"),
        {"u": alice},
    )
    await session.execute(
        text(
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id, expires_at)"
            " VALUES (:u, 'compose', :res, 'k', :d, 200, '{}'::jsonb, :j,"
            " now() + interval '24 hours')"
        ),
        {"u": alice, "res": uuid.uuid4(), "d": "a" * 64, "j": alice_job},
    )
    qid = await session.scalar(
        text(
            "INSERT INTO qualifications (user_id, paper_id, source_id, item_id, item_version_id,"
            " evidence_key, edition_id) VALUES (:u, :p, :s, :i, :v, 'ev', :e) RETURNING id"
        ),
        {
            "u": alice,
            "p": a["paper_id"],
            "s": a["source_id"],
            "i": a["item_id"],
            "v": a["version_id"],
            "e": a["edition_id"],
        },
    )
    await session.execute(
        text(
            "INSERT INTO qualification_matches (user_id, qualification_id, rule_key, reason)"
            ' VALUES (:u, :q, \'r\', \'{"kind": "k", "code": "c", "params": {}}\'::jsonb)'
        ),
        {"u": alice, "q": qid},
    )
    await session.execute(
        text(
            "INSERT INTO item_highlights (user_id, item_version_id, block_index, start_offset,"
            " end_offset, quote) VALUES (:u, :v, 0, 0, 1, 'x')"
        ),
        {"u": alice, "v": a["version_id"]},
    )
    await session.execute(
        text(
            "INSERT INTO item_reads (user_id, edition_id, item_id, read_at)"
            " VALUES (:u, :e, :i, now())"
        ),
        {"u": alice, "e": a["edition_id"], "i": a["item_id"]},
    )
    note_id = await session.scalar(
        text("INSERT INTO notes (user_id, title) VALUES (:u, 'N') RETURNING id"), {"u": alice}
    )
    await session.execute(
        text(
            "INSERT INTO note_sources (note_id, user_id, item_id, item_version_id)"
            " VALUES (:n, :u, :i, :v)"
        ),
        {"n": note_id, "u": alice, "i": a["item_id"], "v": a["version_id"]},
    )
    await session.execute(
        text("INSERT INTO read_clearings (user_id, scope_key) VALUES (:u, 'user')"), {"u": alice}
    )
    for table in ("appearance_prefs", "reader_prefs", "notebook_prefs"):
        if table == "appearance_prefs":
            await session.execute(
                text("INSERT INTO appearance_prefs (user_id, time_preference) VALUES (:u, 'auto')"),
                {"u": alice},
            )
        elif table == "reader_prefs":
            await session.execute(
                text("INSERT INTO reader_prefs (user_id) VALUES (:u)"), {"u": alice}
            )
        else:
            await session.execute(
                text("INSERT INTO notebook_prefs (user_id) VALUES (:u)"), {"u": alice}
            )
    counts = await erase_account(session, user_id=alice)
    assert counts["users"] == 1
    assert counts["editions"] == 1
    assert counts["papers"] == 1
    assert counts["job_requests"] == 1
    assert counts["jobs"] == 1
    assert (
        await session.scalar(
            text("SELECT count(*) FROM papers WHERE id = :p"), {"p": a["paper_id"]}
        )
        == 0
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM editions WHERE id = :e"), {"e": a["edition_id"]}
        )
        == 0
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM item_versions WHERE id = :v"), {"v": a["version_id"]}
        )
        == 0
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM papers WHERE id = :p"), {"p": b["paper_id"]}
        )
        == 1
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM editions WHERE id = :e"), {"e": b["edition_id"]}
        )
        == 1
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM item_versions WHERE id = :v"), {"v": b["version_id"]}
        )
        == 1
    )
    disclosure = erase_disclosure()
    assert disclosure["deletes_owned_papers_and_editions"] is True
    assert disclosure["anonymous_keepsake"] is False
    assert disclosure["backup_expiry"]
