from __future__ import annotations

import types
import typing
import uuid
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.music_follows import ArtistSnapshot
from app.plugins.host import LoadedPlugin
from app.services.ingest import run_ingest
from app.services.music_follows import replace_follows
from tests.compose_fixtures import seed_source
from tests.support import make_user
from thedailytea_sdk.sdk import FollowedArtist, PluginManifest

pytestmark = pytest.mark.slow

MBID = "a74b1b7f-71a5-4011-9441-d0b5e4122711"
OTHER = "b1392450-e666-3926-a536-22c65f834433"


def capture_plugin(*, consume: bool) -> tuple[LoadedPlugin, dict[str, object]]:
    seen: dict[str, object] = {}
    module = types.ModuleType("followsdemo")

    async def fetch(ctx, config) -> object:
        seen["follows"] = ctx.follows
        return []

    typing.cast(typing.Any, module).fetch = fetch
    manifest = PluginManifest(
        id="followsdemo",
        name="Follows Demo",
        version="1",
        sdk=">=1.7,<2.0",
        produces=("article@1",),
        consume_follows=consume,
    )
    return (
        LoadedPlugin(manifest=manifest, module=module, source="builtin", path=Path("followsdemo")),
        seen,
    )


async def seed(session: AsyncSession, user_id: uuid.UUID) -> uuid.UUID:
    source_id = await seed_source(session, user_id=user_id, alias="follows")
    await session.execute(
        text("UPDATE sources SET plugin_id = 'followsdemo' WHERE id = :id"), {"id": source_id}
    )
    return source_id


async def test_opt_in_plugin_receives_owner_follows_read_only(session: AsyncSession) -> None:
    owner = await make_user(session)
    other = await make_user(session)
    await replace_follows(
        session,
        user_id=owner,
        inputs=[ArtistSnapshot(MBID, "Radiohead", "UK rock band")],
        now=datetime(2026, 12, 25, 4, 0, tzinfo=UTC),
    )
    await replace_follows(
        session,
        user_id=other,
        inputs=[ArtistSnapshot(OTHER, "Other", "")],
        now=datetime(2026, 12, 25, 4, 0, tzinfo=UTC),
    )
    source_id = await seed(session, owner)
    plugin, seen = capture_plugin(consume=True)
    async with httpx.AsyncClient() as http:
        result = await run_ingest(
            session,
            user_id=owner,
            source_id=source_id,
            plugins={"followsdemo": plugin},
            http=http,
        )
    assert result.status == "ok"
    follows = seen["follows"]
    assert follows == (FollowedArtist(mbid=MBID, name="Radiohead", disambiguation="UK rock band"),)
    assert isinstance(follows, tuple)
    with pytest.raises(FrozenInstanceError):
        typing.cast(typing.Any, follows[0]).name = "changed"


async def test_plugin_without_opt_in_receives_no_follows_and_identity_is_unchanged(
    session: AsyncSession,
) -> None:
    owner = await make_user(session)
    await replace_follows(
        session,
        user_id=owner,
        inputs=[ArtistSnapshot(MBID, "Radiohead", "")],
        now=datetime(2026, 12, 25, 4, 0, tzinfo=UTC),
    )
    source_id = await seed(session, owner)
    before = await session.scalar(
        text("SELECT config_hash FROM sources WHERE id = :id"), {"id": source_id}
    )
    plugin, seen = capture_plugin(consume=False)
    async with httpx.AsyncClient() as http:
        await run_ingest(
            session,
            user_id=owner,
            source_id=source_id,
            plugins={"followsdemo": plugin},
            http=http,
        )
    assert seen["follows"] == ()
    await replace_follows(
        session,
        user_id=owner,
        inputs=[ArtistSnapshot(MBID, "Radiohead", "changed"), ArtistSnapshot(OTHER, "Other", "")],
        now=datetime(2026, 12, 25, 5, 0, tzinfo=UTC),
    )
    async with httpx.AsyncClient() as http:
        await run_ingest(
            session,
            user_id=owner,
            source_id=source_id,
            plugins={"followsdemo": plugin},
            http=http,
        )
    after = await session.scalar(
        text("SELECT config_hash FROM sources WHERE id = :id"), {"id": source_id}
    )
    assert before == after
