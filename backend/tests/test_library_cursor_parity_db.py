"""Library cursor pages keep exact rows, remaining totals and one-statement cursor SQL."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Database
from app.repositories.errors import NotFoundError
from app.services.paper_library import list_library
from tests.compose_fixtures import seed_item, seed_profile
from tests.paper_library_fixtures import make_source
from tests.support import make_user

pytestmark = pytest.mark.slow

LIMIT = 2


async def _seed(session: AsyncSession) -> tuple[uuid.UUID, uuid.UUID, list[dict[str, Any]]]:
    user_id = await make_user(session, username=f"cursor{uuid.uuid4().hex[:12]}")
    paper_id = await seed_profile(session, user_id=user_id)
    await session.execute(
        text(
            "INSERT INTO plugins (id, version, manifest, loaded)"
            " VALUES ('test', '1', '{\"produces\": [\"rss@1\"]}'::jsonb, true)"
            " ON CONFLICT (id) DO UPDATE SET manifest = EXCLUDED.manifest"
        )
    )
    await session.execute(
        text(
            "INSERT INTO plugins (id, version, manifest, loaded)"
            " VALUES ('other', '1', '{\"produces\": [\"video@1\"]}'::jsonb, true)"
            " ON CONFLICT (id) DO UPDATE SET manifest = EXCLUDED.manifest"
        )
    )
    now = datetime.now(UTC)
    rows: list[dict[str, Any]] = []

    def spec(
        name: str,
        alias: str,
        linked: bool,
        desk: str | None = None,
        treatment: str | None = None,
        tags: tuple[str, ...] = (),
        health: str = "unknown",
        last_at: datetime | None = None,
        plugin_id: str = "test",
        removed: bool = False,
    ) -> dict[str, Any]:
        return {
            "name": name,
            "alias": alias,
            "linked": linked,
            "desk": desk,
            "treatment": treatment,
            "tags": tags,
            "health": health,
            "last_at": last_at,
            "kinds": ["rss"] if plugin_id == "test" else ["video"],
            "plugin_id": plugin_id,
            "removed": removed,
        }

    rows = [
        spec(
            "alpha",
            "alpha",
            True,
            "News",
            "always_feature",
            ("morning",),
            "ok",
            now - timedelta(days=10),
        ),
        spec("beta", "beta-one", True, "Sports", None, ("evening",), "failed", None),
        spec(
            "beta",
            "beta-two",
            True,
            "News",
            None,
            ("morning",),
            "degraded",
            now - timedelta(days=200),
        ),
        spec("Gamma", "gamma", True, None, "list_only", ("tech",), "ok", now - timedelta(days=10)),
        spec("delta", "delta", True, "Sports", None, ("tech",), "unknown", None, "other"),
        spec("Echo", "echo", False, None, None, ("morning",), "ok", now - timedelta(days=10)),
        spec("removed", "removed", True, "News", None, ("morning",), "ok", None, "test", True),
        spec("zeta", "zeta", True, "News", None, ("evening",), "unknown", None),
    ]
    for row in rows:
        source_id = await make_source(
            session,
            user_id=user_id,
            papers=(paper_id,) if row["linked"] else (),
            alias=str(row["alias"]),
            tags=tuple(row["tags"]),
            desk=row["desk"],
            treatment=row["treatment"],
        )
        await session.execute(
            text(
                "UPDATE sources SET name = :name, plugin_id = :plugin_id,"
                " removed_at = CASE WHEN :removed THEN now() ELSE NULL END"
                " WHERE id = :id AND user_id = :user_id"
            ),
            {
                "name": row["name"],
                "plugin_id": row["plugin_id"],
                "removed": row["removed"],
                "id": source_id,
                "user_id": user_id,
            },
        )
        await session.execute(
            text(
                "INSERT INTO source_state (source_id, user_id, health)"
                " VALUES (:s, :u, :h)"
                " ON CONFLICT (source_id) DO UPDATE SET health = EXCLUDED.health"
            ),
            {"s": source_id, "u": user_id, "h": row["health"]},
        )
        if row["last_at"] is not None:
            await seed_item(
                session,
                user_id=user_id,
                source_id=source_id,
                external_id=f"item-{source_id}",
                title=str(row["name"]),
                url=f"https://example.org/{source_id}",
                published_at=row["last_at"],
                created_at=row["last_at"],
            )
        row["id"] = source_id
        row["alias_value"] = row["alias"] if row["linked"] else None
    await session.flush()
    return user_id, paper_id, rows


def _expected(rows: list[dict[str, Any]], **filters: Any) -> list[dict[str, Any]]:
    now = datetime.now(UTC)
    quiet_cutoff = now - timedelta(days=90)

    def matches(row: dict[str, Any]) -> bool:
        if row["removed"]:
            return False
        q = str(filters.get("q", "")).lower()
        if q:
            haystack = [
                str(row["name"]).lower(),
                str(row["alias_value"] or "").lower(),
                *[str(tag).lower() for tag in row["tags"]],
            ]
            if not any(q in value for value in haystack):
                return False
        if filters.get("desk") is not None and (
            not row["linked"] or row["desk"] != filters["desk"]
        ):
            return False
        if filters.get("kind") is not None and filters["kind"] not in row["kinds"]:
            return False
        if filters.get("bundle") is not None and str(filters["bundle"]).lower() not in [
            str(tag).lower() for tag in row["tags"]
        ]:
            return False
        if filters.get("changed") and not (
            row["linked"] and (row["desk"] is not None or row["treatment"] is not None)
        ):
            return False
        if filters.get("in_paper") and not row["linked"]:
            return False
        if filters.get("failing") and row["health"] not in ("failed", "degraded"):
            return False
        last_at = row["last_at"]
        quiet = last_at is None or last_at < quiet_cutoff
        return not (filters.get("quiet") and not quiet)

    return sorted(
        (row for row in rows if matches(row)),
        key=lambda row: (str(row["name"]).lower(), row["id"]),
    )


def _source_fields(row: dict[str, Any]) -> dict[str, Any]:
    quiet = row["last_at"] is None or row["last_at"] < datetime.now(UTC) - timedelta(days=90)
    return {
        "id": row["id"],
        "name": row["name"],
        "alias": row["alias_value"],
        "in_paper": row["linked"],
        "desk": row["desk"] if row["linked"] else None,
        "treatment": row["treatment"] if row["linked"] else None,
        "muted": False,
        "kinds": row["kinds"],
        "tags": list(row["tags"]),
        "health": row["health"],
        "failing": row["health"] in ("failed", "degraded"),
        "quiet": quiet,
        "changed": bool(
            row["linked"] and (row["desk"] is not None or row["treatment"] is not None)
        ),
    }


async def test_cursor_walk_matches_rows_totals_filters_and_sql_shape(
    database: Database, session: AsyncSession
) -> None:
    user_id, paper_id, rows = await _seed(session)
    live = [row for row in rows if not row["removed"]]
    engine = database.engine.sync_engine
    captured: list[str] = []

    def capture(_conn, _cursor, statement, _parameters, _context, _executemany) -> None:
        captured.append(statement)

    cases: tuple[dict[str, Any], ...] = (
        {},
        {"q": "a"},
        {"desk": "News"},
        {"kind": "video"},
        {"bundle": "morning"},
        {"changed": True},
        {"failing": True},
        {"quiet": True},
    )
    for filters in cases:
        expected = _expected(rows, **filters)
        after_name = ""
        after_id: uuid.UUID | None = None
        consumed = 0
        first = True
        while True:
            captured.clear()
            event.listen(engine, "before_cursor_execute", capture)
            try:
                result = await list_library(
                    session,
                    user_id=user_id,
                    profile_id=paper_id,
                    after_name=after_name,
                    after_id=after_id,
                    limit=LIMIT,
                    **filters,
                )
            finally:
                event.remove(engine, "before_cursor_execute", capture)
            assert not any("count(*) OVER ()" in sql for sql in captured)
            assert not any(
                "SELECT id, name, schedule, next_compose_at FROM papers" in sql for sql in captured
            )
            if first:
                assert len(captured) == 4, [sql[:80] for sql in captured]
                assert result.summary is not None
                assert result.summary.total == len(live)
                assert result.summary.in_paper == sum(1 for row in live if row["linked"])
                first = False
            else:
                assert len(captured) == 1, [sql[:80] for sql in captured]
                assert result.summary is None
            slice_rows = expected[consumed : consumed + LIMIT]
            assert [item.id for item in result.page.items] == [row["id"] for row in slice_rows]
            assert [item.name for item in result.page.items] == [row["name"] for row in slice_rows]
            assert result.page.total == len(expected) - consumed
            for item, row in zip(result.page.items, slice_rows, strict=True):
                assert {
                    "id": item.id,
                    "name": item.name,
                    "alias": item.alias,
                    "in_paper": item.in_paper,
                    "desk": item.desk,
                    "treatment": item.treatment,
                    "muted": item.muted,
                    "kinds": item.kinds,
                    "tags": item.tags,
                    "health": item.health,
                    "failing": item.failing,
                    "quiet": item.quiet,
                    "changed": item.changed,
                } == _source_fields(row)
            if not result.page.items:
                break
            consumed += len(result.page.items)
            last = result.page.items[-1]
            after_name = last.name.lower()
            after_id = last.id
        assert consumed == len(expected)


async def test_empty_foreign_and_archived_papers_keep_the_same_contract(
    database: Database, session: AsyncSession
) -> None:
    user_id = await make_user(session, username=f"empty{uuid.uuid4().hex[:12]}")
    paper_id = await seed_profile(session, user_id=user_id)
    engine = database.engine.sync_engine
    captured: list[str] = []

    def capture(_conn, _cursor, statement, _parameters, _context, _executemany) -> None:
        captured.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        first = await list_library(session, user_id=user_id, profile_id=paper_id, limit=LIMIT)
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert first.page.items == []
    assert first.page.total == 0
    assert first.summary is not None
    assert first.summary.total == 0
    assert len(captured) == 4

    captured.clear()
    event.listen(engine, "before_cursor_execute", capture)
    try:
        second = await list_library(
            session,
            user_id=user_id,
            profile_id=paper_id,
            after_name="a",
            after_id=uuid.uuid4(),
            limit=LIMIT,
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert second.page.items == []
    assert second.page.total == 0
    assert second.summary is None
    assert len(captured) == 1

    foreign = await make_user(session, username=f"foreign{uuid.uuid4().hex[:12]}")
    foreign_paper = await seed_profile(session, user_id=foreign)
    await session.flush()
    with pytest.raises(NotFoundError):
        await list_library(session, user_id=user_id, profile_id=foreign_paper, limit=LIMIT)
    with pytest.raises(NotFoundError):
        await list_library(
            session,
            user_id=user_id,
            profile_id=foreign_paper,
            after_name="a",
            after_id=uuid.uuid4(),
            limit=LIMIT,
        )

    await session.execute(
        text("UPDATE papers SET archived_at = now() WHERE id = :p AND user_id = :u"),
        {"p": paper_id, "u": user_id},
    )
    with pytest.raises(NotFoundError):
        await list_library(session, user_id=user_id, profile_id=paper_id, limit=LIMIT)
