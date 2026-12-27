from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.account_export import OMITTED_SECRET_FIELDS, export_account
from tests.manifest_rows import manifest_json
from tests.support import make_user

pytestmark = pytest.mark.slow


async def test_export_packet_scope_omits_secrets_and_sessions(session: AsyncSession) -> None:
    owner = await make_user(session)
    other = await make_user(session)
    paper = await session.scalar(
        text(
            "INSERT INTO papers (user_id, name, schedule)"
            " VALUES (:u, 'P', '{\"schema\": 1}') RETURNING id"
        ),
        {"u": owner},
    )
    other_paper = await session.scalar(
        text(
            "INSERT INTO papers (user_id, name, schedule)"
            " VALUES (:u, 'O', '{\"schema\": 1}') RETURNING id"
        ),
        {"u": other},
    )
    source = await session.scalar(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config_hash, secrets_encrypted)"
            " VALUES (:u, 'rss', 'S', :h, 'top-secret-ciphertext'::bytea) RETURNING id"
        ),
        {"u": owner, "h": uuid.uuid4().hex},
    )
    item = await session.scalar(
        text(
            "INSERT INTO items (user_id, source_id, external_id) VALUES (:u, :s, 'e') RETURNING id"
        ),
        {"u": owner, "s": source},
    )
    version = await session.scalar(
        text(
            "INSERT INTO item_versions (user_id, item_id, type, schema_version, payload,"
            " content_hash, content_hash_version, revision)"
            " VALUES (:u, :i, 'article', 1, '{}'::jsonb, :h, 1, 1) RETURNING id"
        ),
        {"u": owner, "i": item, "h": b"\x01" * 32},
    )
    edition = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count)"
            " VALUES (:e, :p, :u, 1, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, 'curated/14', 14, 'page-plan/14', CAST(:m AS jsonb), 1)"
        ),
        {
            "e": edition,
            "p": paper,
            "u": owner,
            "d": date.today(),
            "now": datetime.now(UTC),
            "m": manifest_json(
                edition_id=edition,
                paper_id=paper,
                local_date=date.today(),
                composed_at=datetime.now(UTC),
                composition_version="curated/14",
                plan_schema_version=14,
                renderer_version="page-plan/14",
            ),
        },
    )
    await session.execute(
        text(
            "INSERT INTO paper_sections (paper_id, section_key, user_id, room, hidden, position)"
            " VALUES (:p, 'news', :u, 'more', true, 2)"
        ),
        {"p": paper, "u": owner},
    )
    await session.execute(
        text(
            "INSERT INTO paper_sections (paper_id, section_key, user_id, room, hidden, position)"
            " VALUES (:p, 'arts', :u, 'less', false, 1)"
        ),
        {"p": paper, "u": owner},
    )
    await session.execute(
        text(
            "INSERT INTO paper_sections (paper_id, section_key, user_id, room, hidden)"
            " VALUES (:p, 'other', :u, 'less', false)"
        ),
        {"p": other_paper, "u": other},
    )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons) VALUES (:e, :u, 'read', 0, :v,"
            ' \'[{"kind":"limit","code":"printed","params":{}}]\'::jsonb)'
        ),
        {"e": edition, "u": owner, "v": version},
    )
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
            " VALUES (:e, :u, 'a4', '{\"pages\": []}'::jsonb)"
        ),
        {"e": edition, "u": owner},
    )
    await session.execute(
        text(
            "INSERT INTO edition_plan_wire (edition_id, user_id, frame_id, page_n, gzip, etag)"
            " VALUES (:e, :u, 'a4', 0, 'gz'::bytea, 'tag')"
        ),
        {"e": edition, "u": owner},
    )
    await session.execute(
        text("INSERT INTO notes (user_id, title, body) VALUES (:u, 'N', 'body')"), {"u": owner}
    )
    await session.execute(
        text(
            "INSERT INTO item_highlights (user_id, item_version_id, block_index, start_offset,"
            " end_offset, quote, origin_edition_id) VALUES (:u, :v, 0, 0, 1, 'q', :e)"
        ),
        {"u": owner, "v": version, "e": edition},
    )
    await session.execute(
        text(
            "INSERT INTO item_reads (user_id, edition_id, item_id, read_at)"
            " VALUES (:u, :e, :i, now())"
        ),
        {"u": owner, "e": edition, "i": item},
    )
    await session.execute(
        text("INSERT INTO recipes (user_id, name, recipe) VALUES (:u, 'R', '{}'::jsonb)"),
        {"u": owner},
    )
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, :h, now() + interval '1 day')"
        ),
        {"u": owner, "h": b"session-secret"},
    )
    await session.execute(
        text(
            "INSERT INTO connections (user_id, provider, external_account_id,"
            " refresh_token_encrypted, access_token_encrypted)"
            " VALUES (:u, 'spotify', 'acct', 'refresh-secret'::bytea, 'access-secret'::bytea)"
        ),
        {"u": owner},
    )
    await session.execute(
        text(
            "INSERT INTO instance_secrets (name, payload)"
            " VALUES ('node-key', 'instance-secret'::bytea)"
        )
    )
    job_id = await session.scalar(
        text("INSERT INTO jobs (kind, user_id) VALUES ('compose', :u) RETURNING id"),
        {"u": owner},
    )
    await session.execute(
        text(
            "INSERT INTO job_requests (user_id, verb, resource_id, idempotency_key,"
            " request_digest, response_status, response, job_id, expires_at)"
            " VALUES (:u, 'compose', :res, 'replay-key', :d, 200, '{}'::jsonb, :j,"
            " now() + interval '24 hours')"
        ),
        {"u": owner, "res": paper, "d": "a" * 64, "j": job_id},
    )
    exported = await export_account(session, user_id=owner)
    packet = exported["packet"]
    assert packet["identity"]["username"]
    assert packet["papers"][0]["id"] == paper
    assert all(row["id"] != other_paper for row in packet["papers"])
    assert [
        (row["paper_id"], row["section_key"], row["room"], row["hidden"], row["position"])
        for row in packet["paper_sections"]
    ] == [
        (paper, "arts", "less", False, 1),
        (paper, "news", "more", True, 2),
    ]
    assert packet["notes"][0]["title"] == "N"
    assert packet["recipes"][0]["name"] == "R"
    assert packet["editions"][0]["id"] == edition
    assert "job_requests" not in packet
    assert exported["artifacts"][0]["edition_id"] == edition
    assert exported["artifacts"][0]["page_plans"]["a4"] == {"pages": []}
    assert exported["artifacts"][0]["wire"][0]["etag"] == "tag"
    raw = json.dumps(exported, default=str)
    for secret in (
        "top-secret-ciphertext",
        "session-secret",
        "refresh-secret",
        "access-secret",
        "instance-secret",
        "replay-key",
        "password_hash",
    ):
        assert secret not in raw
    for field in OMITTED_SECRET_FIELDS:
        assert field not in raw
    assert str(other) not in raw or other not in packet
