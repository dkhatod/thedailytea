"""Shared row builders and statement capture for the edition lookup tests."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.auth import tokens
from tests.compose_fixtures import seed_item, seed_source
from tests.manifest_rows import manifest_json

NOW = datetime(2026, 11, 13, 12, 0, tzinfo=UTC)
COOKIE = "tdt_session"


async def auth(client: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)


def payload(title: str) -> dict[str, object]:
    return {
        "title": title,
        "summary": f"{title}: the harbour board met.",
        "author": "Ana Ruiz",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [{"kind": "paragraph", "text": f"{title}: the harbour board met on Tuesday."}],
    }


REASONS = json.dumps([{"kind": "included", "code": "matched_feed", "params": {"alias": "alpha"}}])


async def seed_versions(
    session: AsyncSession, *, user_id: uuid.UUID, count: int
) -> list[uuid.UUID]:
    source_id = await seed_source(session, user_id=user_id, alias=f"src-{uuid.uuid4().hex[:8]}")
    versions: list[uuid.UUID] = []
    for index in range(count):
        _, version_id = await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"entry-{uuid.uuid4().hex}",
            title=f"Story {index}",
            url=f"https://example.test/story-{index}",
            published_at=NOW,
            payload=payload(f"Story {index}"),
        )
        versions.append(version_id)
    return versions


async def seed_edition(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    number: int,
    edition_id: uuid.UUID | None = None,
    composed_at: datetime = NOW,
    cut_window_count: int = 0,
    cut_seen_count: int = 0,
) -> uuid.UUID:
    edition_id = edition_id or uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at,"
            " trigger, style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count,"
            " cut_window_count, cut_seen_count)"
            " VALUES (:e, :p, :u, :n, :d, :c, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, 'curated/13', 13, 'page-plan/13', CAST(:m AS jsonb), 1, :cw, :cs)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "n": number,
            "d": composed_at.date(),
            "c": composed_at,
            "cw": cut_window_count,
            "cs": cut_seen_count,
            "u": user_id,
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=profile_id,
                number=number,
                local_date=composed_at.date(),
                composed_at=composed_at,
                composition_version="curated/13",
                plan_schema_version=13,
                renderer_version="page-plan/13",
            ),
        },
    )
    return edition_id


async def seed_placement(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    version_id: uuid.UUID,
    position: int = 0,
) -> None:
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons) VALUES (:e, :u, 'read', :pos, :v, CAST(:r AS jsonb))"
        ),
        {
            "e": edition_id,
            "pos": position,
            "v": version_id,
            "r": REASONS,
            "u": user_id,
        },
    )


async def seed_cut(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    item_version_id: uuid.UUID | None = None,
) -> None:
    await session.execute(
        text(
            "INSERT INTO edition_cuts (edition_id, user_id, rundown_group, item_version_id,"
            " reasons) VALUES (:e, :u, 'read', :v, CAST(:r AS jsonb))"
        ),
        {"e": edition_id, "v": item_version_id, "r": REASONS, "u": user_id},
    )


@asynccontextmanager
async def domain_statements(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    on_after: Callable[[], None] | None = None,
) -> AsyncIterator[list[str]]:
    from app.api.v1 import edition_lookup as route

    transport = cast("Any", client._transport)
    engine = cast("AsyncEngine", transport.app.state.engine).sync_engine
    captured: list[str] = []
    active = False
    fired = False
    original = route.edition_by_number

    async def span(*args: Any, **kwargs: Any) -> Any:
        nonlocal active
        active = True
        try:
            return await original(*args, **kwargs)
        finally:
            active = False

    def on_execute(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        if active:
            captured.append(statement)

    def after_execute(
        conn: Any, cursor: Any, statement: str, parameters: Any, context: Any, executemany: Any
    ) -> None:
        nonlocal fired
        if active and on_after is not None and not fired:
            fired = True
            on_after()

    with monkeypatch.context() as scope:
        scope.setattr(route, "edition_by_number", span)
        event.listen(engine, "before_cursor_execute", on_execute)
        event.listen(engine, "after_cursor_execute", after_execute)
        try:
            yield captured
        finally:
            event.remove(engine, "before_cursor_execute", on_execute)
            event.remove(engine, "after_cursor_execute", after_execute)


def assert_summary(
    row: dict[str, Any],
    *,
    edition_id: uuid.UUID,
    number: int,
    composed_at: datetime,
    item_count: int,
    cut_window_count: int,
    cut_seen_count: int,
    cut_count: int,
) -> None:
    assert row["id"] == str(edition_id)
    assert row["number"] == number
    assert datetime.fromisoformat(row["composed_at"].replace("Z", "+00:00")) == composed_at
    assert row["status"] == "ready"
    assert row["item_count"] == item_count
    assert row["cut_window_count"] == cut_window_count
    assert row["cut_seen_count"] == cut_seen_count
    assert row["cut_count"] == cut_count
