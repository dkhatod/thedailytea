"""YouTube duration cap: what the pass skips is stated owed (brief grab-completeness-2)."""

from __future__ import annotations

import pytest

from app.plugins.host import PluginHost
from tests.feeds import REPO_ROOT
from tests.test_plugin_youtube import CHANNEL, FEED_IDS, duration_ctx


@pytest.fixture(scope="module")
def youtube():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "youtube").module


async def test_lengths_past_the_duration_limit_are_stated_owed(youtube) -> None:
    """The duration cap never hides what it skipped: each unread row carries its debt."""
    _fake, ctx, _logged = duration_ctx(youtube)
    items = await youtube.fetch(
        ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}", "duration_limit": 1}
    )
    assert items[0]["payload"]["video"]["duration_s"] == 465
    owed = [
        item
        for item in items[1:]
        if item["payload"]["video"].get("duration_owed") == "duration_limit"
    ]
    assert len(owed) == len(FEED_IDS) - 1, "every row past the limit states the owed length"
    accounting = ctx.state.get("accounting")
    assert isinstance(accounting, dict)
    assert accounting.get("skipped_by_budget") == len(FEED_IDS) - 1
    assert accounting.get("duration_absent") == len(FEED_IDS) - 1


async def test_duration_off_states_no_debt(youtube) -> None:
    """Off is the reader's setting, not a budget that skipped work."""
    _fake, ctx, _logged = duration_ctx(youtube)
    items = await youtube.fetch(ctx, {"url": f"https://www.youtube.com/channel/{CHANNEL}"})
    assert all("duration_owed" not in item["payload"]["video"] for item in items)
    assert not ctx.state.get("accounting")
