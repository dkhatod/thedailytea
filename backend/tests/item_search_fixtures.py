from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.repositories.pool import PoolRepository
from tests.manifest_rows import manifest_json
from tests.support import make_user


async def reader(
    api: httpx.AsyncClient, session: AsyncSession, cleanup: list[uuid.UUID]
) -> uuid.UUID:
    user_id = await make_user(session)
    cleanup.append(user_id)
    raw, digest = tokens.new_session_token()
    await session.execute(
        text("INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (:u, :h, :e)"),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    api.cookies.set("tdt_session", raw)
    return user_id


async def item(
    session: AsyncSession,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    *,
    title: str | None = "Shared title",
    payload: dict | None = None,
    kind: str = "article",
) -> tuple[uuid.UUID, uuid.UUID]:
    repo = PoolRepository(session, user_id=user_id)
    item_id = await repo.item_id(source_id, uuid.uuid4().hex)
    version_id = await repo.insert_version(
        item_id=item_id,
        type=kind,
        schema_version=1,
        title=title,
        url="https://example.invalid/shared",
        canonical_url=None,
        canonical_url_version=None,
        published_at=None,
        payload=payload if payload is not None else {},
        content_hash=uuid.uuid4().bytes * 2,
        content_hash_version=1,
        fetched_at=datetime.now(UTC),
    )
    await session.commit()
    return item_id, version_id


async def reader_for_owner(
    api: httpx.AsyncClient, session: AsyncSession, user_id: uuid.UUID
) -> None:
    raw, digest = tokens.new_session_token()
    await session.execute(
        text("INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (:u, :h, :e)"),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    api.cookies.set("tdt_session", raw)


async def print_item(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    version_id: uuid.UUID,
    number: int = 1,
    position: int = 0,
) -> None:
    edition_id = uuid.uuid4()
    now = datetime.now(UTC)
    await session.execute(
        text(
            "INSERT INTO editions (id, paper_id, user_id, number, local_date, composed_at, trigger,"
            " style_snapshot, source_snapshot, composition_plan, composition_version,"
            " plan_schema_version, renderer_version, artifact_manifest, page_count)"
            " VALUES (:e, :p, :u, :n, :d, :now, 'manual', '{}'::jsonb, '{}'::jsonb,"
            " '{}'::jsonb, 'curated/13', 13, 'page-plan/13', CAST(:m AS jsonb), 1)"
        ),
        {
            "e": edition_id,
            "p": profile_id,
            "u": user_id,
            "n": number,
            "d": now.date(),
            "now": now,
            "m": manifest_json(
                edition_id=edition_id,
                paper_id=profile_id,
                number=number,
                local_date=now.date(),
                composed_at=now,
                composition_version="curated/13",
                plan_schema_version=13,
                renderer_version="page-plan/13",
            ),
        },
    )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, rundown_group, position,"
            " item_version_id, reasons)"
            " VALUES (:e, :u, 'read', :pos, :v,"
            ' \'[{"kind":"limit","code":"printed","params":{}}]\'::jsonb)'
        ),
        {"e": edition_id, "u": user_id, "pos": position, "v": version_id},
    )
    await session.commit()
