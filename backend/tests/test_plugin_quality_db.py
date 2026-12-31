"""The source settings read reports the observed quality tier and capability card."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.plugins.host import LoadedPlugin
from app.services.plugin_quality import record_observed_plugins
from tests.feeds import sign_up

pytestmark = pytest.mark.slow


@pytest.fixture()
async def catalog(session: AsyncSession, plugins: dict[str, LoadedPlugin]) -> AsyncIterator[None]:
    await record_observed_plugins(session, plugins.values())
    await session.commit()
    yield
    await session.execute(text("DELETE FROM plugins"))
    await session.commit()


async def test_settings_read_reports_observed_quality_for_substack_and_rss(
    api, session, users, catalog: None
) -> None:
    await sign_up(api, users)
    substack = await api.post("/v1/sources/substack", json={"handle_or_url": "demo"})
    assert substack.status_code == 201, substack.text
    feed = await api.post(
        "/v1/sources/feed", json={"url": "https://paged.test/feed", "verify": False}
    )
    assert feed.status_code == 201, feed.text
    substack_settings = await api.get(f"/v1/sources/{substack.json()['source_id']}/settings")
    assert substack_settings.status_code == 200, substack_settings.text
    quality = substack_settings.json()["quality"]
    assert quality["tier"] == "bronze"
    assert quality["unmet"] == [
        {"code": "state_roundtrip", "statement": "keeps state between fetches"}
    ]
    assert "does not sandbox" in quality["capability"]
    feed_settings = await api.get(f"/v1/sources/{feed.json()['source_id']}/settings")
    assert feed_settings.status_code == 200, feed_settings.text
    feed_quality = feed_settings.json()["quality"]
    assert feed_quality["tier"] == "gold"
    assert feed_quality["unmet"] == []
    assert "Plugins run as the host worker's code" in feed_quality["capability"]
