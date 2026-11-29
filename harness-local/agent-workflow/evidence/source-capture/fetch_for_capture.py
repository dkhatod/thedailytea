"""One bounded ingest run for the new capture: AniList sources plus one recipe.

The dev DB predates tip's `sources.stated_name` column, so this uses the product's
own plugin host, guarded client and user-scoped pool writer (`version_row`,
`store_batch`) and skips only the source-name update. No broad refresh, no retries.
Prints counts and codes, never a title, body, URL, credential or secret.
"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import load_settings
from app.db import create_async_engine_from_settings
from app.fetch import build_client
from app.fetch.scrape import ScrapeService
from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from app.repositories.pool import PoolRepository
from app.repositories.users import UserRepository
from app.services.ingest import HostContext, _declared, _valid
from app.services.ingest_store import store_batch, version_row

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
USERNAME = "dk0368"
PROFILE_FROM_CORPUS = REPO / "harness-local/corpus/real/watching-2026-11-15.json"


async def main() -> int:
    settings = load_settings()
    profile_id = uuid.UUID(json.loads(PROFILE_FROM_CORPUS.read_text())["profile_id"])
    engine = create_async_engine_from_settings(settings)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    loaded, _ = PluginHost(REPO / "plugins").discover()
    plugins = {plugin.manifest.id: plugin for plugin in loaded}

    async with sessions() as session:
        user = await UserRepository(session).get_account(USERNAME)
        assert user is not None, "dev account missing"
        user_id = user.id
        rows = (
            await session.execute(
                text(
                    "SELECT s.id, s.plugin_id, s.config::text FROM sources s"
                    " JOIN profile_sources ps ON ps.source_id=s.id AND ps.user_id=s.user_id"
                    " WHERE ps.profile_id=:p AND s.plugin_id IN ('anilist','web_recipe')"
                    " ORDER BY s.plugin_id, s.created_at"
                ),
                {"p": profile_id},
            )
        ).fetchall()
    selected = [(uuid.UUID(str(row[0])), str(row[1]), json.loads(row[2])) for row in rows]
    wanted = set(os.environ.get("SOURCE_PLUGINS", "anilist,web_recipe").split(","))
    selected = [row for row in selected if row[1] in wanted]
    print(f"selected sources: {dict(Counter(plugin for _, plugin, _ in selected))}")

    started = datetime.now(UTC).isoformat()
    totals: Counter[str] = Counter()
    async with build_client() as http:
        scraper = ScrapeService(http=http)
        for source_id, plugin_id, config in selected:
            plugin = plugins.get(plugin_id)
            if plugin is None:
                print(f"  {plugin_id}: plugin missing")
                continue
            context = HostContext(
                http=http,
                render=None,
                scrape=scraper.scrape,
                state={},
                now=lambda: datetime.now(UTC),
            )
            outcome = await plugin.module.fetch(context, config)
            if isinstance(outcome, TypedFailure):
                print(f"  {plugin_id}: failed kind={outcome.kind}")
                continue
            declared = set(plugin.manifest.produces)
            rows = [
                version_row(raw)
                for raw in outcome
                if _valid(raw) and _declared(raw, declared)
            ]
            async with sessions() as session:
                appended = await store_batch(
                    PoolRepository(session, user_id=user_id),
                    source_id,
                    rows,
                    datetime.now(UTC),
                )
                await session.commit()
            totals[plugin_id] += appended
            print(f"  {plugin_id}: seen={len(outcome)} appended={appended}")
    print(f"fetch window: {started} .. {datetime.now(UTC).isoformat()}")
    print(f"appended by plugin: {dict(totals)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
