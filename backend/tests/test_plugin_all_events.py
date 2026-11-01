"""The first-party AllEvents plugin, loaded through the real plugin host.

The fixture is a captured slice of a live `allevents.in/blacksburg` render
(2026-10-31, three event cards), so a card-shape change on the site shows up
here. No browser: `ctx.render` is faked.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.sdk import RenderedPage, TypedFailure
from app.services.ingest import HostContext

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "backend/tests/fixtures/all_events/listing.html"
NOW = dt.datetime(2026, 10, 31, 12, 0, tzinfo=dt.UTC)


@pytest.fixture(scope="module")
def all_events():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "all_events")


def _ctx(html: str, status: int = 200, url: str = "https://allevents.in/blacksburg/all"):
    async def render(fetch_url: str) -> RenderedPage:
        assert fetch_url == "https://allevents.in/blacksburg/all"
        return RenderedPage(html=html, final_url=fetch_url, status=status)

    async def never(request: httpx.Request) -> httpx.Response:
        raise AssertionError("all_events must not use ctx.http")

    return HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(never)),
        render=render,
        now=lambda: NOW,
    )


def test_manifest_pins_the_render_sdk_and_a_wide_timeout(all_events) -> None:
    m = all_events.manifest
    assert m.sdk == ">=1.1,<2.0"  # ctx.render exists from 1.1
    assert m.timeout_s == 180  # a render takes 85-115s
    schema = m.config_schema
    assert schema["required"] == ["city"]
    assert schema["properties"]["city"]["readOnly"] is True


def test_extracted_items_match_the_captured_cards(all_events) -> None:
    items = all_events.module.extract_events(FIXTURE.read_text(), NOW)
    assert [i["external_id"] for i in items] == [
        "2300029605129827",
        "210003081992145",
        "3200029571721404",
    ]
    first = items[0]
    assert first["type"] == "event"
    assert first["schema_version"] == 1
    assert first["title"] == "Virginia Tech Hokies vs. Stanford Cardinal"
    assert first["url"] == (
        "https://allevents.in/blacksburg/virginia-tech-hokies-vs-stanford-cardinal/2300029605129827"
    )
    assert first["published_at"] is None
    assert first["payload"]["starts_at"] == "2026-11-13T19:00:00+00:00"
    assert first["payload"]["location"] == "Lane Stadium"


_LINK_RE = r'data-link="[^"]*"'


def test_duplicate_cards_collapse_and_tracking_query_is_dropped(all_events) -> None:
    card = FIXTURE.read_text().split("</li>")[0] + "</li>"
    second = re.sub(
        _LINK_RE, 'data-link="https://allevents.in/blacksburg/x/1?ref=faux"', card, count=1
    )
    items = all_events.module.extract_events("<ul>" + card + second + "</ul>", NOW)
    # Both copies carry the same eid, so the second never reaches the list.
    assert [i["external_id"] for i in items] == [items[0]["external_id"]]
    assert "?ref=" not in items[0]["url"]


def test_tracking_query_is_dropped_from_the_url(all_events) -> None:
    card = FIXTURE.read_text().split("</li>")[0] + "</li>"
    card = re.sub(
        _LINK_RE, 'data-link="https://allevents.in/blacksburg/x/9?ref=faq"', card, count=1
    )
    items = all_events.module.extract_events("<ul>" + card + "</ul>", NOW)
    assert items[0]["url"] == "https://allevents.in/blacksburg/x/9"


def test_year_rolls_forward_for_past_listings(all_events) -> None:
    html = (
        '<ul><li data-link="https://allevents.in/blacksburg/e/1" data-eid="1" class="event-card">'
        '<div class="date">Sat, 31 Oct • 04:00 PM</div>'
        '<div class="title"><a><h3>Old event</h3></a></div>'
        "<li></ul>"
    )
    # Listed in October but fetched in November 2027: assume next year.
    items = all_events.module.extract_events(html, dt.datetime(2027, 11, 1, 12, 0, tzinfo=dt.UTC))
    assert items[0]["payload"]["starts_at"] == "2027-10-31T16:00:00+00:00"


def test_all_listing_date_format_with_explicit_year(all_events) -> None:
    # The /all listing spells the date differently: 'Fri, 13 Nov, 2026 - 07:00 PM'.
    html = (
        '<ul><li data-link="https://allevents.in/blacksburg/e/1" data-eid="1" class="event-card">'
        '<div class="date">Fri, 13 Nov, 2026 - 07:00 PM</div>'
        '<div class="title"><a><h3>All-view event</h3></a></div>'
        "<li></ul>"
    )
    items = all_events.module.extract_events(html, NOW)
    assert items[0]["payload"]["starts_at"] == "2026-11-13T19:00:00+00:00"


async def test_fetch_maps_cards_to_items(all_events) -> None:
    result = await all_events.module.fetch(_ctx(FIXTURE.read_text()), {"city": "blacksburg"})
    assert len(result) == 3
    assert result[0]["external_id"] == "2300029605129827"


@pytest.mark.parametrize(
    ("html", "status", "kind"),
    [
        ("<html>cf challenge</html>", 403, "unreachable"),  # walled: a 403 challenge page
        ("<html>Just a moment...</html>", 200, "unreachable"),
        ("<html><body>empty</body></html>", 200, "parse_error"),
    ],
)
async def test_fetch_typed_failures(all_events, html: str, status: int, kind: str) -> None:
    result = await all_events.module.fetch(_ctx(html, status=status), {"city": "blacksburg"})
    assert isinstance(result, TypedFailure)
    assert result.kind == kind


async def test_fetch_requires_city(all_events) -> None:
    result = await all_events.module.fetch(_ctx(FIXTURE.read_text()), {})
    assert isinstance(result, TypedFailure)
    assert result.kind == "schema_violation"
