from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import TextClause

from app.models import Base
from app.models.triggers import (
    APPEND_GUARD_TABLES,
    SET_UPDATED_AT_TABLES,
    append_guard_trigger_name,
    set_updated_at_trigger_name,
)
from tests.manifest_rows import insert_edition_row
from tests.support import make_user

pytestmark = pytest.mark.slow

REASONS = '[{"kind": "rule", "code": "matched_feed", "params": {}}]'


async def assert_violation(
    session: AsyncSession, statement: str | TextClause, params: dict | None = None
) -> None:
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(
                text(statement) if isinstance(statement, str) else statement, params or {}
            )


async def _seed(session: AsyncSession, user_id: uuid.UUID) -> dict[str, uuid.UUID]:
    suffix = uuid.uuid4().hex
    paper_id = await session.scalar(
        text(
            "INSERT INTO papers (user_id, name, schedule)"
            " VALUES (:u, 'P', '{\"schema\": 1}') RETURNING id"
        ),
        {"u": user_id},
    )
    source_id = await session.scalar(
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config_hash)"
            " VALUES (:u, 'rss', 'S', :h) RETURNING id"
        ),
        {"u": user_id, "h": suffix},
    )
    await session.execute(
        text("INSERT INTO source_state (source_id, user_id) VALUES (:s, :u)"),
        {"s": source_id, "u": user_id},
    )
    run_id = await session.scalar(
        text(
            "INSERT INTO source_runs (user_id, source_id, started_at, finished_at, status)"
            " VALUES (:u, :s, now(), now(), 'ok') RETURNING id"
        ),
        {"u": user_id, "s": source_id},
    )
    item_id = await session.scalar(
        text(
            "INSERT INTO items (user_id, source_id, external_id) VALUES (:u, :s, :e) RETURNING id"
        ),
        {"u": user_id, "s": source_id, "e": suffix},
    )
    version_id = await session.scalar(
        text(
            "INSERT INTO item_versions (user_id, item_id, type, schema_version, payload,"
            " content_hash, content_hash_version, revision, source_run_id)"
            " VALUES (:u, :i, 'article', 1, '{}'::jsonb, :h, 1, 1, :r) RETURNING id"
        ),
        {"u": user_id, "i": item_id, "h": b"\x00" + suffix.encode(), "r": run_id},
    )
    edition_id = uuid.uuid4()
    await insert_edition_row(session, edition_id=edition_id, paper_id=paper_id, user_id=user_id)
    assert all((paper_id, source_id, run_id, item_id, version_id, edition_id))
    return {
        "paper_id": paper_id,
        "source_id": source_id,
        "run_id": run_id,
        "item_id": item_id,
        "version_id": version_id,
        "edition_id": edition_id,
    }


async def _cut(
    session: AsyncSession,
    *,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    version_id: uuid.UUID | None = None,
    source_id: uuid.UUID | None = None,
) -> uuid.UUID:
    value = await session.scalar(
        text(
            "INSERT INTO edition_cuts (edition_id, user_id, rundown_group, item_version_id,"
            " source_id, reasons) VALUES (:e, :u, 'read', :v, :s, CAST(:r AS jsonb)) RETURNING id"
        ),
        {"e": edition_id, "u": user_id, "v": version_id, "s": source_id, "r": REASONS},
    )
    assert value is not None
    return value


async def test_clean_baseline_has_exactly_the_40_application_tables(session: AsyncSession) -> None:
    rows = await session.execute(
        text(
            "SELECT table_name FROM information_schema.tables"
            " WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
            " AND table_name <> 'alembic_version' ORDER BY table_name"
        )
    )
    live = {row[0] for row in rows}
    assert live == set(Base.tables)
    assert len(live) == 40
    for gone in (
        "profiles",
        "profile_sources",
        "profile_desks",
        "follow_episodes",
        "profile_item_seen",
        "invites",
        "audit_log",
    ):
        assert gone not in live
    columns = await session.execute(
        text(
            "SELECT table_name, column_name FROM information_schema.columns"
            " WHERE table_schema = 'public'"
        )
    )
    live_columns = {(row[0], row[1]) for row in columns}
    for gone in (
        ("users", "email"),
        ("users", "interests"),
        ("sessions", "revoked_at"),
        ("sources", "schedule_override"),
        ("sources", "allow_external_processing"),
        ("sources", "catalog_ref"),
        ("editions", "status"),
        ("editions", "geometry"),
        ("editions", "type_spec"),
        ("edition_items", "display"),
        ("edition_page_plans", "schema_version"),
    ):
        assert gone not in live_columns


async def test_triggers_match_the_catalog_inventory(session: AsyncSession) -> None:
    rows = await session.execute(
        text(
            "SELECT c.relname, t.tgname FROM pg_trigger t"
            " JOIN pg_class c ON c.oid = t.tgrelid"
            " JOIN pg_namespace n ON n.oid = c.relnamespace"
            " WHERE NOT t.tgisinternal AND n.nspname = 'public'"
        )
    )
    live = {(row[0], row[1]) for row in rows}
    expected = {(table, set_updated_at_trigger_name(table)) for table in SET_UPDATED_AT_TABLES} | {
        (table, append_guard_trigger_name(table)) for table in APPEND_GUARD_TABLES
    }
    assert live == expected


async def test_schedule_schema_is_generated_and_not_writable(session: AsyncSession) -> None:
    user = await make_user(session)
    await assert_violation(
        session,
        "INSERT INTO papers (user_id, name, schedule)"
        " VALUES (:u, 'P', '{\"days\": [\"mon\"]}'::jsonb)",
        {"u": user},
    )
    value = await session.scalar(
        text(
            "INSERT INTO papers (user_id, name, schedule)"
            " VALUES (:u, 'P', '{\"schema\": 2}'::jsonb)"
            " RETURNING schedule_schema"
        ),
        {"u": user},
    )
    assert value == 2


async def test_jobs_cancelled_state_and_active_dedupe(session: AsyncSession) -> None:
    user = await make_user(session)
    job = await session.scalar(
        text(
            "INSERT INTO jobs (kind, user_id, state)"
            " VALUES ('compose', :u, 'cancelled') RETURNING id"
        ),
        {"u": user},
    )
    assert job is not None
    await session.execute(
        text("INSERT INTO jobs (kind, user_id, dedupe_key) VALUES ('compose', :u, 'd1')"),
        {"u": user},
    )
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            await session.execute(
                text("INSERT INTO jobs (kind, user_id, dedupe_key) VALUES ('compose', :u, 'd1')"),
                {"u": user},
            )


async def test_source_runs_finished_matches_running_status(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    await assert_violation(
        session,
        "INSERT INTO source_runs (user_id, source_id, started_at, finished_at, status)"
        " VALUES (:u, :s, now(), now(), 'running')",
        {"u": user, "s": ids["source_id"]},
    )
    await assert_violation(
        session,
        "INSERT INTO source_runs (user_id, source_id, started_at, finished_at, status)"
        " VALUES (:u, :s, now(), NULL, 'ok')",
        {"u": user, "s": ids["source_id"]},
    )
    assert (
        await session.scalar(
            text("SELECT count(*) FROM source_runs WHERE user_id = :u"), {"u": user}
        )
        == 1
    )


async def test_cross_tenant_composite_edges_are_rejected(session: AsyncSession) -> None:
    alice = await make_user(session)
    bob = await make_user(session)
    a = await _seed(session, alice)
    b = await _seed(session, bob)
    await assert_violation(
        session,
        "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
        " item_version_id, reasons)"
        " VALUES (:e, :u, 'read', 0, :v, CAST(:r AS jsonb))",
        {"e": b["edition_id"], "u": bob, "v": a["version_id"], "r": REASONS},
    )
    await assert_violation(
        session,
        "INSERT INTO edition_cuts (edition_id, user_id, rundown_group, item_version_id, reasons)"
        " VALUES (:e, :u, 'read', :v, CAST(:r AS jsonb))",
        {"e": b["edition_id"], "u": bob, "v": a["version_id"], "r": REASONS},
    )
    await assert_violation(
        session,
        "INSERT INTO item_highlights (user_id, item_version_id, block_index,"
        " start_offset, end_offset, quote)"
        " VALUES (:u, :v, 0, 0, 1, 'x')",
        {"u": bob, "v": a["version_id"]},
    )
    await assert_violation(
        session,
        "INSERT INTO qualifications (user_id, paper_id, source_id, item_id,"
        " item_version_id, evidence_key, edition_id)"
        " VALUES (:u, :p, :s, :i, :v, 'e', :e)",
        {
            "u": bob,
            "p": b["paper_id"],
            "s": b["source_id"],
            "i": a["item_id"],
            "v": a["version_id"],
            "e": b["edition_id"],
        },
    )
    await assert_violation(
        session,
        "INSERT INTO qualifications (user_id, paper_id, source_id, item_id,"
        " item_version_id, evidence_key)"
        " VALUES (:u, :p, :s, :i, :v, 'wrong-triple')",
        {
            "u": alice,
            "p": a["paper_id"],
            "s": b["source_id"],
            "i": a["item_id"],
            "v": a["version_id"],
        },
    )
    await assert_violation(
        session,
        "INSERT INTO source_state (source_id, user_id) VALUES (:s, :u)",
        {"s": a["source_id"], "u": bob},
    )


async def test_item_versions_source_run_pointer_set_null_preserves_user(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    await session.execute(text("DELETE FROM source_runs WHERE id = :r"), {"r": ids["run_id"]})
    row = await session.execute(
        text("SELECT source_run_id, user_id FROM item_versions WHERE id = :v"),
        {"v": ids["version_id"]},
    )
    run_id, owner = row.one()
    assert run_id is None
    assert owner == user


async def test_cut_pointers_set_null_preserve_user_and_snapshots(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    cut_id = await _cut(
        session,
        edition_id=ids["edition_id"],
        user_id=user,
        version_id=ids["version_id"],
        source_id=ids["source_id"],
    )
    await session.execute(text("DELETE FROM item_versions WHERE id = :v"), {"v": ids["version_id"]})
    await session.execute(text("DELETE FROM items WHERE id = :i"), {"i": ids["item_id"]})
    await session.execute(text("DELETE FROM sources WHERE id = :s"), {"s": ids["source_id"]})
    row = await session.execute(
        text(
            "SELECT item_version_id, source_id, user_id, title_snapshot"
            " FROM edition_cuts WHERE id = :c"
        ),
        {"c": cut_id},
    )
    version_id, source_id, owner, _ = row.one()
    assert version_id is None and source_id is None
    assert owner == user


async def test_highlight_origin_set_null_keeps_mark(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    highlight_id = await session.scalar(
        text(
            "INSERT INTO item_highlights (user_id, item_version_id, block_index, start_offset,"
            " end_offset, quote, origin_edition_id) VALUES (:u, :v, 0, 0, 1, 'x', :e) RETURNING id"
        ),
        {"u": user, "v": ids["version_id"], "e": ids["edition_id"]},
    )
    await session.execute(
        text("DELETE FROM edition_items WHERE edition_id = :e"), {"e": ids["edition_id"]}
    )
    await session.execute(
        text("DELETE FROM edition_cuts WHERE edition_id = :e"), {"e": ids["edition_id"]}
    )
    await session.execute(text("DELETE FROM editions WHERE id = :e"), {"e": ids["edition_id"]})
    row = await session.execute(
        text("SELECT origin_edition_id, user_id FROM item_highlights WHERE id = :h"),
        {"h": highlight_id},
    )
    origin, owner = row.one()
    assert origin is None and owner == user


async def test_qualification_evidence_survives_edition_delete_and_dies_with_paper(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    qualification_id = await session.scalar(
        text(
            "INSERT INTO qualifications (user_id, paper_id, source_id, item_id, item_version_id,"
            " evidence_key, edition_id) VALUES (:u, :p, :s, :i, :v, 'ev', :e) RETURNING id"
        ),
        {
            "u": user,
            "p": ids["paper_id"],
            "s": ids["source_id"],
            "i": ids["item_id"],
            "v": ids["version_id"],
            "e": ids["edition_id"],
        },
    )
    await session.execute(
        text("DELETE FROM edition_items WHERE edition_id = :e"), {"e": ids["edition_id"]}
    )
    await session.execute(
        text("DELETE FROM edition_cuts WHERE edition_id = :e"), {"e": ids["edition_id"]}
    )
    await session.execute(
        text("DELETE FROM publication_requests WHERE edition_id = :e"), {"e": ids["edition_id"]}
    )
    await session.execute(text("DELETE FROM editions WHERE id = :e"), {"e": ids["edition_id"]})
    row = await session.execute(
        text("SELECT edition_id, user_id FROM qualifications WHERE id = :q"),
        {"q": qualification_id},
    )
    edition_id, owner = row.one()
    assert edition_id is None and owner == user
    await session.execute(
        text("DELETE FROM paper_sources WHERE paper_id = :p"), {"p": ids["paper_id"]}
    )
    await session.execute(
        text("DELETE FROM paper_sections WHERE paper_id = :p"), {"p": ids["paper_id"]}
    )
    await session.execute(text("DELETE FROM papers WHERE id = :p"), {"p": ids["paper_id"]})
    remaining = await session.scalar(
        text("SELECT count(*) FROM qualifications WHERE id = :q"), {"q": qualification_id}
    )
    assert remaining == 0


async def test_append_only_guards_deny_update_bulk_and_upsert(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    statements = [
        "UPDATE editions SET number = number WHERE id = :e",
        "UPDATE item_versions SET title = title WHERE id = :v",
        "UPDATE edition_items SET position = position WHERE edition_id = :e",
        "UPDATE edition_page_plans SET frame_id = frame_id WHERE edition_id = :e",
        "UPDATE edition_plan_wire SET etag = etag WHERE edition_id = :e",
        "UPDATE edition_pictures SET credit = credit WHERE edition_id = :e",
        "UPDATE publication_requests SET request_key = request_key WHERE edition_id = :e",
        "UPDATE qualifications SET evidence_key = evidence_key WHERE edition_id = :e",
        "UPDATE qualification_matches SET rule_key = rule_key WHERE user_id = :u",
    ]
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons)"
            " VALUES (:e, :u, 'read', 0, :v, CAST(:r AS jsonb))"
        ),
        {"e": ids["edition_id"], "u": user, "v": ids["version_id"], "r": REASONS},
    )
    await _cut(session, edition_id=ids["edition_id"], user_id=user, version_id=ids["version_id"])
    await session.execute(
        text(
            "INSERT INTO edition_page_plans (edition_id, user_id, frame_id, page_plan)"
            " VALUES (:e, :u, 'a4', '{}'::jsonb)"
        ),
        {"e": ids["edition_id"], "u": user},
    )
    await session.execute(
        text(
            "INSERT INTO edition_plan_wire (edition_id, user_id, frame_id, page_n, gzip, etag)"
            " VALUES (:e, :u, 'a4', 0, 'x'::bytea, 't')"
        ),
        {"e": ids["edition_id"], "u": user},
    )
    await session.execute(
        text(
            "INSERT INTO edition_pictures (edition_id, user_id, digest, source_digest,"
            " input_digest, transform, source_url, media_type, width_px, height_px, bytes)"
            " VALUES (:e, :u, :d, :d, :d, 'rendition-v1', 'https://example.test/a.jpg',"
            " 'image/webp', 1, 1, 'x'::bytea)"
        ),
        {"e": ids["edition_id"], "u": user, "d": "a" * 64},
    )
    await session.execute(
        text(
            "INSERT INTO publication_requests (user_id, paper_id, request_key, edition_id)"
            " VALUES (:u, :p, 'k', :e)"
        ),
        {"u": user, "p": ids["paper_id"], "e": ids["edition_id"]},
    )
    qid = await session.scalar(
        text(
            "INSERT INTO qualifications (user_id, paper_id, source_id, item_id, item_version_id,"
            " evidence_key, edition_id) VALUES (:u, :p, :s, :i, :v, 'ev', :e) RETURNING id"
        ),
        {
            "u": user,
            "p": ids["paper_id"],
            "s": ids["source_id"],
            "i": ids["item_id"],
            "v": ids["version_id"],
            "e": ids["edition_id"],
        },
    )
    await session.execute(
        text(
            "INSERT INTO qualification_matches (user_id, qualification_id, rule_key, reason)"
            ' VALUES (:u, :q, \'r\', \'{"kind": "k", "code": "c", "params": {}}\'::jsonb)'
        ),
        {"u": user, "q": qid},
    )
    params = {
        "e": ids["edition_id"],
        "v": ids["version_id"],
        "u": user,
        "p": ids["paper_id"],
        "s": ids["source_id"],
        "i": ids["item_id"],
        "r": ids["run_id"],
    }
    for statement in statements:
        with pytest.raises(DBAPIError):
            async with session.begin_nested():
                await session.execute(text(statement), params)
    with pytest.raises(SQLAlchemyError):
        async with session.begin_nested():
            await session.execute(
                text(
                    "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
                    " item_version_id, reasons) VALUES (:e, :u, 'read', 0, :v, CAST(:r AS jsonb))"
                    " ON CONFLICT (edition_id, item_version_id) DO UPDATE SET position = 5"
                ),
                {"e": ids["edition_id"], "u": user, "v": ids["version_id"], "r": REASONS},
            )
    with pytest.raises(DBAPIError):
        async with session.begin_nested():
            await session.execute(
                text(
                    "UPDATE edition_items SET position = 9 FROM edition_items src"
                    " WHERE edition_items.id = src.id AND edition_items.edition_id = :e"
                ),
                {"e": ids["edition_id"]},
            )
    with pytest.raises(DBAPIError):
        async with session.begin_nested():
            await session.execute(
                text("UPDATE edition_cuts SET rundown_group = 'x' WHERE user_id = :u"), {"u": user}
            )


async def test_pointer_guard_allows_only_null_transition(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    cut_id = await _cut(
        session,
        edition_id=ids["edition_id"],
        user_id=user,
        version_id=ids["version_id"],
        source_id=ids["source_id"],
    )
    await session.execute(
        text("UPDATE edition_cuts SET item_version_id = NULL WHERE id = :c"), {"c": cut_id}
    )
    await session.execute(
        text("UPDATE edition_cuts SET source_id = NULL WHERE id = :c"), {"c": cut_id}
    )
    row = await session.execute(
        text("SELECT item_version_id, source_id, user_id FROM edition_cuts WHERE id = :c"),
        {"c": cut_id},
    )
    version_id, source_id, owner = row.one()
    assert version_id is None and source_id is None and owner == user
    with pytest.raises(DBAPIError):
        async with session.begin_nested():
            await session.execute(
                text("UPDATE edition_cuts SET rundown_group = 'more' WHERE id = :c"), {"c": cut_id}
            )


async def test_reason_shapes_are_structured_objects(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    await assert_violation(
        session,
        "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
        " item_version_id, reasons)"
        ' VALUES (:e, :u, \'read\', 0, :v, \'[{"kind": "k", "code": "c"}]\'::jsonb)',
        {"e": ids["edition_id"], "u": user, "v": ids["version_id"]},
    )
    qid = await session.scalar(
        text(
            "INSERT INTO qualifications (user_id, paper_id, source_id, item_id, item_version_id,"
            " evidence_key, edition_id) VALUES (:u, :p, :s, :i, :v, 'ev', :e) RETURNING id"
        ),
        {
            "u": user,
            "p": ids["paper_id"],
            "s": ids["source_id"],
            "i": ids["item_id"],
            "v": ids["version_id"],
            "e": ids["edition_id"],
        },
    )
    await assert_violation(
        session,
        "INSERT INTO qualification_matches (user_id, qualification_id, rule_key, reason)"
        ' VALUES (:u, :q, \'bad\', \'{"kind": "k", "params": {}}\'::jsonb)',
        {"u": user, "q": qid},
    )


async def test_updated_at_trigger_bumps_server_field(session: AsyncSession) -> None:
    user = await make_user(session)
    recipe_id = await session.scalar(
        text(
            "INSERT INTO recipes (user_id, name, recipe, updated_at)"
            " VALUES (:u, 'n', '{}'::jsonb, '2000-01-01T00:00:00Z') RETURNING id"
        ),
        {"u": user},
    )
    await session.execute(text("UPDATE recipes SET name = 'm' WHERE id = :r"), {"r": recipe_id})
    updated = await session.scalar(
        text("SELECT updated_at FROM recipes WHERE id = :r"), {"r": recipe_id}
    )
    assert updated.year >= 2024


async def test_note_sources_require_exact_version(session: AsyncSession) -> None:
    user = await make_user(session)
    ids = await _seed(session, user)
    note_id = await session.scalar(
        text("INSERT INTO notes (user_id, title) VALUES (:u, 'N') RETURNING id"), {"u": user}
    )
    await assert_violation(
        session,
        "INSERT INTO note_sources (note_id, user_id, item_id, item_version_id)"
        " VALUES (:n, :u, :i, NULL)",
        {"n": note_id, "u": user, "i": ids["item_id"]},
    )
    await session.execute(
        text(
            "INSERT INTO note_sources (note_id, user_id, item_id, item_version_id)"
            " VALUES (:n, :u, :i, :v)"
        ),
        {"n": note_id, "u": user, "i": ids["item_id"], "v": ids["version_id"]},
    )
