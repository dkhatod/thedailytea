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
    assert m.timeout_s == 180  # a cold walled render measures ~20s; wide margin
    schema = m.config_schema
    assert schema["required"] == ["city"]
    assert schema["properties"]["city"]["readOnly"] is True
    # Every config key the plugin reads is declared, so the settings card can
    # render it and the API can validate it.
    assert set(schema["properties"]) == {"city", "window", "limit", "timezone"}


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


def test_select_today_keeps_only_the_day(all_events) -> None:
    # The fixture lists Nov 13 and 14; viewed from Nov 13, one event is today's.
    now = dt.datetime(2026, 11, 13, 0, 0, tzinfo=dt.UTC)
    items = all_events.module.extract_events(FIXTURE.read_text(), now)
    kept = all_events.module.select(items, "today", 50, now)
    assert [i["external_id"] for i in kept] == ["2300029605129827"]


def test_select_all_window_and_limit(all_events) -> None:
    items = all_events.module.extract_events(FIXTURE.read_text(), NOW)
    assert len(all_events.module.select(items, "all", 50, NOW)) == 3
    assert len(all_events.module.select(items, "all", 2, NOW)) == 2
    # A quiet day is a normal answer, not an error.
    assert all_events.module.select(items, "today", 50, NOW) == []


def _card(eid: int, date: str, title: str = "T") -> str:
    link = f"https://allevents.in/blacksburg/e/{eid}"
    return (
        f'<li data-link="{link}" data-eid="{eid}" class="event-card">'
        f'<div class="date">{date}</div>'
        f'<div class="title"><a><h3>{title}</h3></a></div><li>'
    )


def test_select_leaves_over_events_to_the_composer(all_events) -> None:
    # One owner for "over": the composition layer's time axis (ADR-0037), not a
    # second copy in the plugin. The plugin reports what the listing holds.
    from app.composition.itemtime import is_current

    html = _card(1, "Fri, 23 Oct, 2026 - 07:00 PM") + _card(2, "Fri, 31 Oct, 2026 - 07:00 PM")
    items = all_events.module.extract_events(html, NOW)
    kept = all_events.module.select(items, "all", 50, NOW)
    assert [i["external_id"] for i in kept] == ["1", "2"]
    over = dt.datetime.fromisoformat(str(items[0]["payload"]["starts_at"]))
    live = dt.datetime.fromisoformat(str(items[1]["payload"]["starts_at"]))
    assert is_current("event", over, NOW) is False
    assert is_current("event", live, NOW) is True


def test_select_keeps_an_event_within_the_stale_buffer(all_events) -> None:
    # Over by the site's clock, within the 12h buffer: kept, never dropped early.
    html = _card(1, "Fri, 31 Oct, 2026 - 05:00 PM")  # 5pm local, fetched at 12:00 UTC
    items = all_events.module.extract_events(html, NOW)
    assert len(all_events.module.select(items, "all", 50, NOW)) == 1


def test_select_rolls_a_yearless_listing_into_next_year(all_events) -> None:
    # No year, a week old: a recurring listing, so next year — never dropped.
    html = _card(1, "Fri, 23 Oct \u2022 07:00 PM")
    items = all_events.module.extract_events(html, NOW)
    assert len(all_events.module.select(items, "all", 50, NOW)) == 1


@pytest.mark.parametrize(
    ("config", "count"),
    [
        ({"city": "blacksburg", "window": "all", "limit": 2}, 2),
        ({"city": "blacksburg", "window": "today"}, 0),
    ],
)
async def test_fetch_honors_window_and_limit(all_events, config: dict, count: int) -> None:
    result = await all_events.module.fetch(_ctx(FIXTURE.read_text()), config)
    assert len(result) == count


@pytest.mark.parametrize(
    ("html", "status", "kind"),
    [
        ("<html>cf challenge</html>", 403, "unreachable"),  # walled: a 403 challenge page
        ("<html>Just a moment...</html>", 200, "unreachable"),
    ],
)
async def test_fetch_typed_failures(all_events, html: str, status: int, kind: str) -> None:
    result = await all_events.module.fetch(_ctx(html, status=status), {"city": "blacksburg"})
    assert isinstance(result, TypedFailure)
    assert result.kind == kind


async def test_an_empty_listing_is_a_normal_answer(all_events) -> None:
    """A quiet city day keeps the source; it is not a parse failure."""
    result = await all_events.module.fetch(
        _ctx("<html><body>empty</body></html>"), {"city": "blacksburg"}
    )
    assert result == []


async def test_fetch_requires_city(all_events) -> None:
    result = await all_events.module.fetch(_ctx(FIXTURE.read_text()), {})
    assert isinstance(result, TypedFailure)
    assert result.kind == "schema_violation"


@pytest.mark.parametrize(
    "config",
    [
        {"city": "blacksburg", "window": "sometimes"},
        {"city": "blacksburg", "limit": 0},
        {"city": "blacksburg", "limit": 10_000},
        {"city": "blacksburg", "limit": True},
        {"city": "blacksburg", "timezone": "Mars/Olympus"},
    ],
)
async def test_a_present_but_wrong_config_value_is_a_typed_failure(
    all_events, config: dict
) -> None:
    # Absent keys take the schema default (a row stored before the API
    # materialised defaults); a present-but-wrong value never gets a silent
    # guess, because the failure lands in `source_runs` where a user sees it.
    result = await all_events.module.fetch(_ctx(FIXTURE.read_text()), config)
    assert isinstance(result, TypedFailure)
    assert result.kind == "schema_violation"


# --- The city's clock (ADR-0037) -------------------------------------------


def test_starts_at_reads_the_listing_in_the_citys_zone(all_events) -> None:
    # 7pm in Blacksburg is midnight UTC the next day: the item must carry the
    # instant, not the wall clock stamped as UTC.
    html = _card(1, "Fri, 13 Nov, 2026 - 07:00 PM")
    items = all_events.module.extract_events(html, NOW, "America/New_York")
    assert items[0]["payload"]["starts_at"] == "2026-11-14T00:00:00+00:00"
    assert items[0]["payload"]["timezone"] == "America/New_York"


def test_today_is_the_citys_day_not_utcs(all_events) -> None:
    # 02:00 UTC on 1 Nov is 22:00 on 31 Oct in New York. The 31 Oct 8pm event is
    # "today" there; the 1 Nov 8pm event is not.
    now = dt.datetime(2026, 11, 1, 2, 0, tzinfo=dt.UTC)
    html = _card(1, "Sat, 31 Oct, 2026 - 08:00 PM") + _card(2, "Sun, 01 Nov, 2026 - 08:00 PM")

    zoned = all_events.module.extract_events(html, now, "America/New_York")
    assert [
        i["external_id"]
        for i in all_events.module.select(zoned, "today", 50, now, "America/New_York")
    ] == ["1"]

    # Read as UTC (no zone configured), the same listing picks the other event:
    # that is the bug the zone setting removes.
    unzoned = all_events.module.extract_events(html, now)
    assert [i["external_id"] for i in all_events.module.select(unzoned, "today", 50, now)] == [
        "2"
    ]
