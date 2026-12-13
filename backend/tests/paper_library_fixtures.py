"""What the paper-settings suites share: the app, a reader, and one paper's sources.

Routes commit, so a test's session rollback cannot clear what a request wrote:
`client` sweeps the ids in `_CREATED` in dependency order once the test ends.
Four modules need that teardown and the readers and papers that go with it —
the library listing and one link (`test_paper_library_api.py`), following a feed
(`test_paper_sources_api.py`), the desks a paper shows
(`test_paper_desks_api.py`), and creating a paper (`test_papers_api.py`).

A case in those modules that commits without taking `client` gets no sweep from
here: it takes `cleanup` (from `tests.fixtures_db`) and appends the id it made.
`test_paper_sources_api.py`'s two repository-level cases do exactly that.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.db import Database
from app.main import create_app
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

COOKIE = "tdt_session"
NOW = datetime(2026, 10, 18, 6, 0, tzinfo=UTC)
_CREATED: list[uuid.UUID] = []


# Routes commit, so the session's rollback cannot clear these rows. Delete each
# owned table before its owner: a paper pins its sources, an edition pins its
# items, and a read pins its edition.
_SWEEP = (
    "DELETE FROM item_reads WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_item_seen WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_cuts WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_items WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_page_plans WHERE user_id = ANY(:ids)",
    "DELETE FROM editions WHERE user_id = ANY(:ids)",
    "DELETE FROM profile_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c
    await app.state.engine.dispose()
    await session.rollback()
    if _CREATED:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": _CREATED})
        _CREATED.clear()
    await session.commit()


async def reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session, username=f"t{uuid.uuid4().hex[:12]}", password="abcd")
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {
            "u": user_id,
            "h": digest,
            "e": datetime.now(UTC) + timedelta(days=1),
        },
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)
    _CREATED.append(user_id)
    return user_id


async def make_paper(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    return await seed_profile(session, user_id=user_id)


async def make_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    papers: tuple[uuid.UUID, ...],
    alias: str,
    tags: tuple[str, ...] = (),
    desk: str | None = None,
    treatment: str | None = None,
) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias=alias, tags=tags)
    for paper_id in papers:
        await link_source(
            session, user_id=user_id, profile_id=paper_id, source_id=source_id, alias=alias
        )
        if desk is not None or treatment is not None:
            await session.execute(
                text(
                    "UPDATE profile_sources SET desk = :d, treatment = :t"
                    " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
                ),
                {"d": desk, "t": treatment, "u": user_id, "p": paper_id, "s": source_id},
            )
    await session.flush()
    return source_id


async def read_link(
    session: AsyncSession, user_id: uuid.UUID, paper_id: uuid.UUID, source_id: uuid.UUID
) -> dict[str, object] | None:
    row = await session.execute(
        text(
            "SELECT desk, treatment, muted FROM profile_sources"
            " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
        ),
        {"u": user_id, "p": paper_id, "s": source_id},
    )
    record = row.mappings().first()
    return dict(record) if record is not None else None


async def compose_once(
    session: AsyncSession, *, user_id: uuid.UUID, paper_id: uuid.UUID, source_id: uuid.UUID
) -> tuple[uuid.UUID, list[uuid.UUID]]:
    _item_id, _version = await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=f"m{uuid.uuid4().hex[:10]}",
        title="A story in the paper",
        url=f"https://m.example/{uuid.uuid4().hex[:10]}",
        published_at=NOW - timedelta(hours=1),
    )
    await session.commit()
    edition_id = await ComposeService(session).compose(paper_id, now=NOW, trigger="manual")
    await session.commit()
    rows = await session.execute(
        text(
            "SELECT v.item_id FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :e ORDER BY ei.position"
        ),
        {"e": edition_id},
    )
    return edition_id, [row[0] for row in rows]


async def follow_episodes(
    session: AsyncSession, user_id: uuid.UUID, paper_id: uuid.UUID, source_id: uuid.UUID
) -> list[tuple[str, bool]]:
    """(episode id, is_open) per follow episode of one paper+source, in order."""
    rows = await session.execute(
        text(
            "SELECT id, closed_at FROM follow_episodes"
            " WHERE user_id = :u AND profile_id = :p AND source_id = :s"
            " ORDER BY opened_at, id"
        ),
        {"u": user_id, "p": paper_id, "s": source_id},
    )
    return [(str(r[0]), r[1] is None) for r in rows]
