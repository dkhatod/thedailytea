"""Item search index demand: trigram index, ordered page index and exact prose extraction."""

from __future__ import annotations

import json
from typing import Any, cast

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.repositories.item_search import ItemSearchRepository
from tests.compose_fixtures import seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow


def _walk(node: dict[str, Any]) -> list[dict[str, Any]]:
    nodes = [node]
    for child in node.get("Plans", []):
        nodes.extend(_walk(child))
    return nodes


def _indexes(plan: dict[str, Any]) -> set[str]:
    return {node["Index Name"] for node in _walk(plan) if node.get("Index Name")}


async def test_item_search_schema_has_generated_search_text_and_indexes(
    session: AsyncSession,
) -> None:
    column = (
        await session.execute(
            text(
                "SELECT is_generated, generation_expression FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = 'item_versions'"
                " AND column_name = 'search_text'"
            )
        )
    ).one_or_none()
    assert column is not None
    assert column[0] == "ALWAYS"
    assert "item_version_search_text" in column[1]
    function = await session.scalar(
        text("SELECT proname FROM pg_proc WHERE proname = 'item_version_search_text'")
    )
    assert function == "item_version_search_text"
    indexdefs = dict(
        (
            await session.execute(
                text(
                    "SELECT indexname, indexdef FROM pg_indexes"
                    " WHERE schemaname = 'public' AND tablename IN ('item_versions', 'items')"
                )
            )
        ).all()
    )
    assert "USING gin (search_text gin_trgm_ops)" in indexdefs["item_versions_search_text_trgm_idx"]
    assert "USING btree (user_id, created_at DESC, id DESC)" in indexdefs["items_user_created_idx"]


async def test_search_text_function_keeps_only_searchable_prose(session: AsyncSession) -> None:
    payload = {
        "summary": "Summary needle",
        "body": [
            {"kind": "paragraph", "text": "Paragraph needle"},
            {"kind": "heading", "text": "Heading needle"},
            {"kind": "quote", "text": "Quote needle"},
            {"kind": "code", "text": "Code needle"},
            {"kind": "list", "items": ["List needle", {"text": "objectneedle"}, 7]},
            {"kind": "image", "url": "https://image.invalid/secretneedle"},
            {"kind": "paragraph", "text": 42},
            None,
        ],
        "hiddenneedle": "unused",
    }
    value = await session.scalar(
        text("SELECT item_version_search_text(:title, CAST(:payload AS jsonb))"),
        {"title": "Title needle", "payload": json.dumps(payload)},
    )
    assert value is not None
    for needle in (
        "Title needle",
        "Summary needle",
        "Paragraph needle",
        "Heading needle",
        "Quote needle",
        "Code needle",
        "List needle",
    ):
        assert needle in value
    for hidden in ("objectneedle", "secretneedle", "hiddenneedle", "unused"):
        assert hidden not in value


async def test_search_uses_ordered_probe_and_trigram_fallback_indexes(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    source = await seed_source(session, user_id=user, alias="Orchid Gazette")
    count = 3000
    await session.execute(
        text(
            "INSERT INTO items (user_id, source_id, external_id, created_at)"
            " SELECT :u, :s, 'ext-' || g, now() - (g * interval '1 minute')"
            " FROM generate_series(1, CAST(:count AS integer)) AS g"
        ),
        {"u": user, "s": source, "count": count},
    )
    await session.execute(
        text(
            "INSERT INTO item_versions (user_id, item_id, type, schema_version, title, payload,"
            " content_hash, content_hash_version, fetched_at, revision)"
            " SELECT :u, i.id, 'article', 1,"
            " CASE WHEN i.external_id = 'ext-1' THEN 'alpha rareneedle'"
            " ELSE 'Article ' || i.external_id END,"
            " jsonb_build_object('summary', CASE WHEN i.external_id = 'ext-1'"
            " THEN 'rare summary' ELSE 'ordinary summary' END,"
            " 'body', jsonb_build_array(jsonb_build_object('kind','paragraph',"
            " 'text', repeat('common phrase body ', 40)))),"
            " decode(repeat('00', 32), 'hex'), 1, i.created_at + interval '1 second', 1"
            " FROM items i WHERE i.user_id = :u"
        ),
        {"u": user},
    )
    await session.commit()
    await session.execute(text("ANALYZE items"))
    await session.execute(text("ANALYZE item_versions"))
    await session.execute(text("ANALYZE sources"))
    engine = cast("AsyncEngine", session.bind).sync_engine
    captured: list[tuple[str, dict[str, Any]]] = []

    def capture(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        captured.append((statement, dict(parameters)))

    repo = ItemSearchRepository(session, user_id=user)
    event.listen(engine, "before_cursor_execute", capture)
    try:
        rare = await repo.search(terms=["rareneedle"], limit=21, cursor=None, seen_only=False)
        rare_statements = list(captured)
        captured.clear()
        common = await repo.search(terms=["common"], limit=21, cursor=None, seen_only=False)
        common_statements = list(captured)
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert len(rare) == 1
    assert len(common) == 21
    assert len(rare_statements) == 2
    assert len(common_statements) == 1
    connection = await session.connection()
    await session.execute(text("SET LOCAL enable_seqscan = off"))

    async def explain(statement: str, parameters: dict[str, Any]) -> dict[str, Any]:
        result = await connection.exec_driver_sql(
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + statement, parameters
        )
        return result.scalar_one()[0]["Plan"]

    probe_plan = await explain(*rare_statements[0])
    fallback_plan = await explain(*rare_statements[1])
    common_plan = await explain(*common_statements[0])
    gin_plan = await explain(
        "SELECT item_id FROM item_versions WHERE search_text ILIKE %(pattern)s",
        {"pattern": "%rareneedle%"},
    )
    assert "items_user_created_idx" in _indexes(probe_plan)
    assert "search_text ILIKE" in rare_statements[1][0]
    assert fallback_plan["Node Type"]
    assert "item_versions_search_text_trgm_idx" in _indexes(gin_plan)
    assert "items_user_created_idx" in _indexes(common_plan)
