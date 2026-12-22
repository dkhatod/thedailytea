"""YouTube API version hashing: channel counters are volatile, facts are content."""

from __future__ import annotations

import httpx
import pytest

from app.core.ingest_versions import should_insert_version
from app.plugins.host import PluginHost
from app.services.ingest_store import version_row
from tests.feeds import REPO_ROOT
from tests.test_plugin_youtube import (
    CHANNEL_RESOURCE,
    WITH_KEY,
    FakeYouTube,
    api_video,
    by_id,
)


@pytest.fixture(scope="module")
def youtube():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "youtube").module


async def test_api_channel_counters_never_make_a_new_version(youtube) -> None:
    """Channel statistics move on every API fetch; they are not content."""
    first = by_id(await youtube.fetch(FakeYouTube().ctx(), {**WITH_KEY, "limit": 2}))
    bumped = {
        **CHANNEL_RESOURCE,
        "statistics": {
            **CHANNEL_RESOURCE["statistics"],
            "subscriberCount": "20000001",
            "viewCount": "5000009999",
            "videoCount": "1801",
        },
    }
    again = by_id(
        await youtube.fetch(
            FakeYouTube(channels=httpx.Response(200, json={"items": [bumped]})).ctx(),
            {**WITH_KEY, "limit": 2},
        )
    )
    a, b = first["yt:video:vid00000000"], again["yt:video:vid00000000"]
    assert a["payload"]["video"]["stats"] == b["payload"]["video"]["stats"]
    assert a["payload"]["video"]["channel"]["views"] != b["payload"]["video"]["channel"]["views"]
    left, right = version_row(a), version_row(b)
    assert left["content_hash"] == right["content_hash"]
    assert not should_insert_version(
        new_hash=right["content_hash"], latest_hash=left["content_hash"]
    )


async def test_api_facts_field_change_makes_a_new_version(youtube) -> None:
    first = by_id(await youtube.fetch(FakeYouTube().ctx(), {**WITH_KEY, "limit": 1}))
    changed = api_video("vid00000000", tags=["different"])
    again = by_id(
        await youtube.fetch(
            FakeYouTube(videos=httpx.Response(200, json={"items": [changed]})).ctx(),
            {**WITH_KEY, "limit": 1},
        )
    )
    a, b = first["yt:video:vid00000000"], again["yt:video:vid00000000"]
    assert a["payload"]["video"]["tags"] != b["payload"]["video"]["tags"]
    assert version_row(a)["content_hash"] != version_row(b)["content_hash"]
