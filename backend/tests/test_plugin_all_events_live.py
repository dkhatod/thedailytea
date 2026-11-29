"""The real London extract for AllEvents (TASK-DK0489).

The first-party cases stay in `test_plugin_all_events`; this module owns the
captured page and the assertions that a live card keeps its venue, image and price
without emitting an event past the grace.
"""

from __future__ import annotations

import datetime as dt

import httpx

from app.plugins.sdk import RenderedPage
from app.services.ingest import HostContext
from tests.test_plugin_all_events import (
    NOW as NOW,
)
from tests.test_plugin_all_events import (
    REPO_ROOT,
    _card,
)
from tests.test_plugin_all_events import (
    all_events as all_events,
)

LIVE_FIXTURE = REPO_ROOT / "backend/tests/fixtures/all_events/london-live-minimal.html"
LIVE_NOW = dt.datetime(2026, 11, 28, 22, 49, 4, tzinfo=dt.UTC)


def _live_items(all_events):
    return all_events.module.extract_events(
        LIVE_FIXTURE.read_text(), LIVE_NOW, "Europe/London"
    )


def test_live_extract_keeps_image_venue_price_and_address(all_events) -> None:
    by_id = {item["external_id"]: item["payload"] for item in _live_items(all_events)}
    assert set(by_id) == {
        "2400027759178439",
        "2400030669218959",
        "100030684494546",
        "2600031129322152",
    }

    image = by_id["2400030669218959"]["image"]
    assert isinstance(image["url"], str) and image["url"].startswith("https://")
    assert isinstance(image["width"], int) and image["width"] >= 64
    assert isinstance(image["height"], int) and image["height"] >= 64

    located = by_id["2400027759178439"]
    assert located["venue"], "a stated location line must keep a venue"
    assert located["address"], "a stated ' - ' suffix must keep an address"
    assert located["location"].startswith(located["venue"])
    assert located["location"].endswith(located["address"])

    priced = by_id["100030684494546"]
    assert isinstance(priced["price"], str) and priced["price"].strip()
    assert all(payload["timezone"] == "Europe/London" for payload in by_id.values())


def test_location_class_tokens_survive_drift(all_events) -> None:
    # The failure message names the contract, so a renamed class is loud.
    assert all(item["payload"].get("venue") for item in _live_items(all_events)), (
        "location* class tokens must be matched by prefix, not by class == 'location'"
    )


def test_absent_price_is_not_invented(all_events) -> None:
    priced = "100030684494546"
    for item in _live_items(all_events):
        if item["external_id"] != priced:
            assert "price" not in item["payload"], "no price was shown on this card"


def test_avatar_pictures_are_not_the_banner(all_events) -> None:
    for item in _live_items(all_events):
        image = item["payload"]["image"]
        assert image["width"] >= 64 and image["height"] >= 64, (
            "a 20x20 avatar is not the event's banner"
        )


def test_a_banner_without_a_stated_size_has_no_dimensions(all_events) -> None:
    html = _card(1, "Fri, 13 Nov, 2026 - 07:00 PM").replace(
        '<div class="date">',
        '<div class="banner-cont" data-src="https://cdn.test/no-size.jpg"></div>'
        '<div class="date">',
    )
    image = all_events.module.extract_events(html, NOW)[0]["payload"]["image"]
    assert image["url"] == "https://cdn.test/no-size.jpg"
    assert "width" not in image and "height" not in image


def test_events_past_the_grace_are_not_emitted(all_events) -> None:
    kept = all_events.module.select(
        _live_items(all_events), "all", 50, LIVE_NOW, "Europe/London"
    )
    ids = [item["external_id"] for item in kept]
    assert "2600031129322152" not in ids, "an event over 12 h past must not be emitted"
    assert "2400027759178439" in ids, "an event inside the grace is still live"
    assert len(ids) == 3


async def test_fetch_drops_past_events_too(all_events) -> None:
    html = LIVE_FIXTURE.read_text()

    async def render(url: str) -> RenderedPage:
        return RenderedPage(html=html, final_url=url, status=200)

    async def never(request: httpx.Request) -> httpx.Response:
        raise AssertionError("all_events must not use ctx.http")

    ctx = HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(never)),
        render=render,
        now=lambda: LIVE_NOW,
    )
    result = await all_events.module.fetch(
        ctx, {"city": "london", "timezone": "Europe/London"}
    )
    assert "2600031129322152" not in [item["external_id"] for item in result]


def test_past_grace_matches_the_composers_constant(all_events) -> None:
    from app.composition.itemtime import ITEM_TIME_GRACE

    assert all_events.module.PAST_GRACE == ITEM_TIME_GRACE
