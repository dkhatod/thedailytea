"""The first-party concerts plugin, loaded through the real plugin host."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from app.plugins.host import PluginHost
from app.services.ingest import HostContext
from thedailytea_sdk.sdk import TypedFailure

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "concerts"
CALENDAR = (FIXTURES / "calendar.ics").read_bytes()
ATTRACTIONS = json.loads((FIXTURES / "ticketmaster_attractions.json").read_text())
EVENTS = json.loads((FIXTURES / "ticketmaster_events.json").read_text())
NOW = dt.datetime(2026, 12, 25, 12, 0, tzinfo=dt.UTC)
SECRET = "tm-secret-xyz-123"
CALENDAR_WATCH = "calendar:https://venue.example/calendar.ics"


@pytest.fixture(scope="module")
def concerts():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "concerts").module


def _ctx(handler, *, state=None, logs=None, now=NOW):
    def _log(level: str, message: str, *args: object) -> None:
        if logs is not None:
            logs.append((level, message % args if args else message))

    return HostContext(
        http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        state={} if state is None else state,
        log=_log if logs is not None else (lambda *_: None),
        now=lambda: now,
    )


def _schema_validates(manifest, config: dict[str, Any]) -> bool:
    from jsonschema import Draft202012Validator

    return Draft202012Validator(manifest.config_schema).is_valid(config)


def test_manifest_declares_watch_identity_optional_secret_and_bounded_locations(concerts) -> None:
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    m = next(p for p in loaded if p.manifest.id == "concerts").manifest
    assert m.id == "concerts"
    assert m.name == "Concerts & live shows"
    assert m.sdk == ">=1.7,<2.0"
    assert m.consume_follows is True
    assert m.produces == ("event@1",)
    assert m.timeout_s == 45
    schema = cast(dict[str, Any], m.config_schema)
    assert schema["required"] == ["watch"]
    props = schema["properties"]
    assert set(props) == {
        "watch",
        "api_key",
        "locations",
        "artists_filter",
        "max_artists",
        "days_ahead",
        "limit",
    }
    assert props["watch"]["readOnly"] is True
    assert props["api_key"]["secret"] is True
    assert props["api_key"].get("readOnly") is None
    assert props["locations"]["type"] == "array"
    assert props["locations"]["maxItems"] == 5
    item = props["locations"]["items"]
    assert set(item["properties"]) == {"label", "city", "region", "country", "postal_code"}
    assert item["additionalProperties"] is False
    assert not {"latitude", "longitude", "lat", "lng", "coordinates"} & set(item["properties"])
    assert props["days_ahead"]["minimum"] == 1
    assert props["days_ahead"]["maximum"] == 365
    assert props["limit"]["minimum"] == 1
    assert props["limit"]["maximum"] == 50
    assert _schema_validates(m, {"watch": CALENDAR_WATCH})
    assert _schema_validates(m, {"watch": "artist:Radiohead"})
    assert _schema_validates(m, {"watch": "artist:tm:K8vZ9175BhV"})
    assert _schema_validates(
        m,
        {
            "watch": "artist:Radiohead",
            "locations": [
                {
                    "city": "Chicago",
                    "region": "IL",
                    "country": "US",
                    "postal_code": "60614",
                    "label": "Home",
                }
            ],
        },
    )
    assert not _schema_validates(m, {"watch": "calendar:http://venue.example/calendar.ics"})
    assert not _schema_validates(m, {"watch": "calendar:https://venue.example/shows"})
    assert not _schema_validates(m, {"watch": "artist:"})
    assert not _schema_validates(
        m, {"watch": "calendar:https://venue.example/a.ics", "locations": [{"lat": 1}]}
    )


def test_match_calendar_url_is_pure_and_accepts_only_https_ics(concerts) -> None:
    assert (
        concerts.match_calendar_url("https://venue.example/calendar.ics")
        == "https://venue.example/calendar.ics"
    )
    assert (
        concerts.match_calendar_url("https://venue.example/a.ICS?token=1")
        == "https://venue.example/a.ICS?token=1"
    )
    assert concerts.match_calendar_url("http://venue.example/calendar.ics") is None
    assert concerts.match_calendar_url("https://venue.example/shows") is None
    assert concerts.match_calendar_url("https://venue.example/event/1.ics/download") is None
    assert concerts.match_calendar_url("calendar:https://venue.example/a.ics") is None


async def test_keyless_calendar_fetch_maps_ics_fixture(concerts) -> None:
    calls: list[httpx.Request] = []
    logs: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=CALENDAR, headers={"content-type": "text/calendar"})

    result = await concerts.fetch(
        _ctx(handler, logs=logs),
        {"watch": CALENDAR_WATCH, "days_ahead": 180, "limit": 20, "artists_filter": ""},
    )
    assert isinstance(result, list)
    assert [i["external_id"] for i in result] == [
        "evt-9@example.test",
        "evt-1@example.test",
        "evt-11@example.test",
        "evt-7@example.test",
        "evt-8@example.test",
    ]
    assert len(calls) == 1
    assert str(calls[0].url) == "https://venue.example/calendar.ics"
    assert "text/calendar" in calls[0].headers["accept"]
    assert "apikey" not in str(calls[0].url)
    first = result[1]
    assert first["type"] == "event"
    assert first["schema_version"] == 1
    assert first["title"] == "Radiohead Live"
    assert first["url"] == "https://venue.example/events/radiohead"
    assert first["published_at"] is None
    payload = first["payload"]
    assert set(payload) == {
        "starts_at",
        "timezone",
        "location",
        "venue",
        "address",
        "open_at",
        "source_name",
    }
    assert dt.datetime.fromisoformat(str(payload["starts_at"])) == dt.datetime(
        2027, 1, 1, 2, 0, tzinfo=dt.UTC
    )
    assert payload["timezone"] == "America/Chicago"
    assert payload["location"] == "Lincoln Hall, 2424 N Lincoln Ave"
    assert payload["venue"] == "Lincoln Hall"
    assert payload["address"] == "2424 N Lincoln Ave"
    assert payload["open_at"] == "source"
    assert payload["source_name"] == "Hideout Chicago Shows"
    no_link = result[4]
    assert no_link["url"] == "https://venue.example/calendar.ics"
    assert set(no_link["payload"]) == {"starts_at", "timezone", "open_at", "source_name"}
    assert not any(
        k in payload
        for k in ("image", "images", "description", "info", "pleaseNote", "summary", "body")
    )
    logged = " ".join(m for _, m in logs)
    assert "cancelled=1" in logged and "recurring=1" in logged and "duplicate=1" in logged
    assert "Radiohead" not in logged and "Lincoln" not in logged


async def test_calendar_artists_filter_is_whole_word_casefold_and_accepts_a_list(concerts) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=CALENDAR)

    result = await concerts.fetch(
        _ctx(handler),
        {"watch": CALENDAR_WATCH, "artists_filter": "late show\nRADIOHEAD"},
    )
    assert isinstance(result, list)
    assert [i["external_id"] for i in result] == [
        "evt-9@example.test",
        "evt-1@example.test",
        "evt-7@example.test",
    ]
    assert all("Radioheadish" not in i["title"] for i in result)
    single = await concerts.fetch(
        _ctx(handler), {"watch": CALENDAR_WATCH, "artists_filter": "radiohead"}
    )
    assert isinstance(single, list)
    assert [i["external_id"] for i in single] == ["evt-1@example.test", "evt-7@example.test"]


async def test_calendar_limit_and_days_ahead_are_applied(concerts) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=CALENDAR)

    limited = await concerts.fetch(_ctx(handler), {"watch": CALENDAR_WATCH, "limit": 2})
    assert isinstance(limited, list)
    assert [i["external_id"] for i in limited] == ["evt-9@example.test", "evt-1@example.test"]
    near = await concerts.fetch(_ctx(handler), {"watch": CALENDAR_WATCH, "days_ahead": 7})
    assert isinstance(near, list)
    assert [i["external_id"] for i in near] == ["evt-9@example.test", "evt-1@example.test"]
    for bad in (
        {"watch": CALENDAR_WATCH, "limit": 0},
        {"watch": CALENDAR_WATCH, "limit": 51},
        {"watch": CALENDAR_WATCH, "days_ahead": 0},
        {"watch": CALENDAR_WATCH, "days_ahead": 366},
        {"watch": "calendar:https://venue.example/shows"},
        {"watch": "artist:"},
        {"watch": CALENDAR_WATCH, "artists_filter": 3},
        {"watch": CALENDAR_WATCH, "locations": [{"city": "Chicago", "lat": 1}]},
        {"watch": "artist:Radiohead", "locations": [{"city": str(i)} for i in range(6)]},
    ):
        failure = await concerts.fetch(_ctx(handler), bad)
        assert isinstance(failure, TypedFailure)
        assert failure.kind == "schema_violation"


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (401, "auth_required"),
        (403, "auth_required"),
        (404, "not_found"),
        (429, "rate_limited"),
        (500, "unreachable"),
        (400, "refused"),
    ],
)
async def test_calendar_http_failures_are_typed(concerts, status: int, kind: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status)

    result = await concerts.fetch(_ctx(handler), {"watch": CALENDAR_WATCH})
    assert isinstance(result, TypedFailure)
    assert result.kind == kind


async def test_calendar_rejects_malformed_document_and_allows_empty_calendar(concerts) -> None:
    async def call(body: bytes):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=body)

        return await concerts.fetch(_ctx(handler), {"watch": CALENDAR_WATCH})

    bad = await call(b"<html>not a calendar</html>")
    assert isinstance(bad, TypedFailure) and bad.kind == "parse_error"
    empty = await call(b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n")
    assert empty == []


async def test_calendar_never_sends_a_stored_api_key(concerts) -> None:
    calls: list[httpx.Request] = []
    logs: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=CALENDAR)

    result = await concerts.fetch(
        _ctx(handler, logs=logs),
        {"watch": CALENDAR_WATCH, "api_key": SECRET},
    )
    assert isinstance(result, list) and result
    assert SECRET not in str(calls[0].url)
    assert SECRET not in repr(calls[0].headers)
    assert SECRET not in repr(result)
    assert SECRET not in " ".join(m for _, m in logs)


def test_calendar_past_grace_mirrors_the_composer(concerts) -> None:
    from app.core.itemtime import ITEM_TIME_GRACE

    assert concerts.PAST_GRACE == ITEM_TIME_GRACE


async def test_artist_watch_without_key_is_auth_required_and_makes_no_request(concerts) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise AssertionError("must not call the provider without an api key")

    result = await concerts.fetch(_ctx(handler), {"watch": "artist:Radiohead"})
    assert isinstance(result, TypedFailure)
    assert result.kind == "auth_required"
    assert calls == []


async def test_artist_name_resolves_and_maps_ticketmaster_fixture(concerts) -> None:
    calls: list[httpx.Request] = []
    logs: list[tuple[str, str]] = []
    state: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.url.host == "app.ticketmaster.com"
        if request.url.path.endswith("/attractions.json"):
            p = request.url.params
            assert p["keyword"] == "Radiohead"
            assert p["classificationName"] == "music"
            assert p["sort"] == "relevance,desc"
            assert p["size"] == "5"
            assert p["apikey"] == SECRET
            return httpx.Response(200, json=ATTRACTIONS)
        assert request.url.path.endswith("/events.json")
        p = request.url.params
        assert p["attractionId"] == "K8vZ9175BhV"
        assert p["city"] == "Chicago"
        assert p["stateCode"] == "IL"
        assert p["countryCode"] == "US"
        assert p["postalCode"] == "60614"
        assert p["sort"] == "date,asc"
        assert p["size"] == "20"
        assert p["startDateTime"] == "2026-12-25T12:00:00Z"
        assert p["endDateTime"] == "2027-06-23T12:00:00Z"
        assert p["apikey"] == SECRET
        assert not {"latlong", "geoPoint", "radius", "unit"} & set(p)
        return httpx.Response(200, json=EVENTS)

    ctx = _ctx(handler, state=state, logs=logs)
    config = {
        "watch": "artist:Radiohead",
        "api_key": SECRET,
        "locations": [
            {
                "label": "Home",
                "city": "Chicago",
                "region": "IL",
                "country": "US",
                "postal_code": "60614",
            }
        ],
        "limit": 20,
        "days_ahead": 180,
    }
    result = await concerts.fetch(ctx, config)
    assert isinstance(result, list)
    assert [i["external_id"] for i in result] == ["GRACE", "G5diZfkn0B-bh", "RESCHED", "POSTPONED"]
    assert [str(c.url.path).rsplit("/", 1)[-1] for c in calls] == [
        "attractions.json",
        "events.json",
    ]
    show = result[1]
    assert show["type"] == "event" and show["schema_version"] == 1
    assert show["title"] == "Radiohead"
    assert show["url"] == "https://www.ticketmaster.com/event/G5diZfkn0B-bh"
    assert show["published_at"] is None
    payload = show["payload"]
    assert set(payload) == {
        "starts_at",
        "timezone",
        "venue",
        "location",
        "address",
        "price",
        "open_at",
        "source_name",
        "artist",
        "location_label",
    }
    assert dt.datetime.fromisoformat(str(payload["starts_at"])) == dt.datetime(
        2026, 12, 31, 20, 0, tzinfo=dt.UTC
    )
    assert payload["timezone"] == "America/Chicago"
    assert payload["venue"] == "Lincoln Hall"
    assert payload["location"] == "Chicago, IL"
    assert payload["address"] == "2424 N Lincoln Ave, Chicago, IL 60614"
    assert payload["price"] == "45-75 USD"
    assert payload["open_at"] == "source"
    assert payload["source_name"] == "Ticketmaster"
    assert payload["artist"] == {
        "provider": "ticketmaster",
        "id": "K8vZ9175BhV",
        "name": "Radiohead",
    }
    assert payload["location_label"] == "Home"
    assert not any(
        k in payload
        for k in ("image", "images", "description", "info", "pleaseNote", "summary", "body")
    )
    assert result[2]["payload"]["status"] == "rescheduled"
    assert result[3]["payload"]["status"] == "postponed"
    logged = " ".join(m for _, m in logs)
    assert "cancelled=1" in logged and "undated=3" in logged and "past=1" in logged
    assert SECRET not in logged and SECRET not in repr(result) and SECRET not in json.dumps(state)
    assert "K8vZ9175BhV" in json.dumps(state)
    again = await concerts.fetch(ctx, config)
    assert isinstance(again, list) and [i["external_id"] for i in again] == [
        i["external_id"] for i in result
    ]
    assert [str(c.url.path).rsplit("/", 1)[-1] for c in calls].count("attractions.json") == 1


async def test_artist_tm_id_skips_attraction_search(concerts) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.url.path.endswith("/events.json")
        assert request.url.params["attractionId"] == "TMID123"
        assert "keyword" not in request.url.params
        assert "city" not in request.url.params
        return httpx.Response(200, json=EVENTS)

    result = await concerts.fetch(_ctx(handler), {"watch": "artist:tm:TMID123", "api_key": SECRET})
    assert isinstance(result, list) and result
    assert [str(c.url.path).rsplit("/", 1)[-1] for c in calls] == ["events.json"]
    assert result[0]["payload"]["artist"] == {"provider": "ticketmaster", "id": "TMID123"}


async def test_artist_unmatched_or_ambiguous_name_skips_without_guessing(concerts) -> None:
    for doc in (
        {"_embedded": {"attractions": [{"id": "OTHER123", "name": "Radiohead Tribute"}]}},
        {
            "_embedded": {
                "attractions": [
                    {"id": "ONE", "name": "Radiohead"},
                    {"id": "TWO", "name": "Radiohead"},
                ]
            }
        },
        {},
    ):
        calls: list[httpx.Request] = []
        logs: list[tuple[str, str]] = []

        def handler(request: httpx.Request, doc=doc, calls=calls) -> httpx.Response:
            calls.append(request)
            assert request.url.path.endswith("/attractions.json")
            return httpx.Response(200, json=doc)

        result = await concerts.fetch(
            _ctx(handler, logs=logs), {"watch": "artist:Radiohead", "api_key": SECRET}
        )
        assert result == []
        assert [str(c.url.path).rsplit("/", 1)[-1] for c in calls] == ["attractions.json"]
        assert any("ambiguous" in m or "unmatched" in m for _, m in logs)


@pytest.mark.parametrize(
    ("status", "kind"), [(401, "auth_required"), (429, "rate_limited"), (500, "unreachable")]
)
async def test_artist_provider_failures_are_typed_and_never_echo_the_key(
    concerts, status: int, kind: str
) -> None:
    logs: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text="provider said no")

    result = await concerts.fetch(
        _ctx(handler, logs=logs), {"watch": "artist:Radiohead", "api_key": SECRET}
    )
    assert isinstance(result, TypedFailure) and result.kind == kind
    assert SECRET not in repr(result) and SECRET not in " ".join(m for _, m in logs)


async def test_artist_multiple_locations_dedupe_tags_and_bound_requests(concerts) -> None:
    calls: list[httpx.Request] = []
    shared = {
        "id": "SHARED",
        "name": "Radiohead",
        "url": "https://www.ticketmaster.com/event/SHARED",
        "dates": {"start": {"dateTime": "2027-01-20T20:00:00Z"}, "status": {"code": "onsale"}},
        "_embedded": {
            "venues": [
                {
                    "name": "Venue",
                    "city": {"name": "Chicago"},
                    "state": {"stateCode": "IL"},
                    "country": {"countryCode": "US"},
                    "timezone": "America/Chicago",
                }
            ],
            "attractions": [{"id": "K8vZ9175BhV", "name": "Radiohead"}],
        },
    }
    local = {
        "CHI": {
            **shared,
            "id": "CHI",
            "name": "Chicago Show",
            "dates": {"start": {"dateTime": "2027-01-15T20:00:00Z"}, "status": {"code": "onsale"}},
        },
        "AUS": {
            **shared,
            "id": "AUS",
            "name": "Austin Show",
            "dates": {"start": {"dateTime": "2027-01-16T20:00:00Z"}, "status": {"code": "onsale"}},
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path.endswith("/attractions.json"):
            return httpx.Response(200, json=ATTRACTIONS)
        city = request.url.params.get("city")
        assert city in ("Chicago", "Austin")
        return httpx.Response(
            200,
            json={"_embedded": {"events": [shared, local["CHI" if city == "Chicago" else "AUS"]]}},
        )

    result = await concerts.fetch(
        _ctx(handler),
        {
            "watch": "artist:Radiohead",
            "api_key": SECRET,
            "locations": [
                {"label": "Home", "city": "Chicago", "region": "IL", "country": "US"},
                {"label": "Travel", "city": "Austin", "region": "TX", "country": "US"},
            ],
        },
    )
    assert isinstance(result, list)
    assert [i["external_id"] for i in result] == ["CHI", "AUS", "SHARED"]
    by_id = {i["external_id"]: i for i in result}
    assert by_id["CHI"]["payload"]["location_label"] == "Home"
    assert by_id["AUS"]["payload"]["location_label"] == "Travel"
    assert by_id["SHARED"]["payload"]["location_label"] == "Home"
    assert [str(c.url.path).rsplit("/", 1)[-1] for c in calls] == [
        "attractions.json",
        "events.json",
        "events.json",
    ]
    city_calls = [c.url.params.get("city") for c in calls if c.url.path.endswith("/events.json")]
    assert city_calls == ["Chicago", "Austin"]


async def test_search_artist_candidates_returns_followup_adapter_rows(concerts) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=ATTRACTIONS)

    rows = await concerts.search_artist_candidates(_ctx(handler), SECRET, "Radiohead", 5)
    assert isinstance(rows, list)
    assert rows[0]["id"] == "K8vZ9175BhV"
    assert rows[0]["display_name"] == "Radiohead"
    assert rows[0]["source_name"] == "Ticketmaster"
    assert rows[0]["config"] == {"watch": "artist:tm:K8vZ9175BhV"}
    assert "avatar_url" not in rows[0]
    assert SECRET not in repr(rows)


async def test_calendar_source_name_falls_back_to_host_and_ignores_alarms(concerts) -> None:
    body = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:alarm@example.test
SUMMARY:Alarm Show
DTSTART:20270101T200000Z
LOCATION:Hall
BEGIN:VALARM
SUMMARY:Wrong alarm summary
DESCRIPTION:Wrong alarm description
END:VALARM
URL:https://venue.example/alarm
END:VEVENT
END:VCALENDAR
"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    result = await concerts.fetch(_ctx(handler), {"watch": CALENDAR_WATCH})
    assert isinstance(result, list) and len(result) == 1
    assert result[0]["title"] == "Alarm Show"
    assert result[0]["payload"]["source_name"] == "venue.example"
    assert result[0]["payload"]["venue"] == "Hall"
    assert "description" not in result[0]["payload"]
