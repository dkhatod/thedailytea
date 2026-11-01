"""Facets: one typed view of an item, built from stored fields only (§4, §14 T1).

The design's proof is three properties: every string a look can draw already
exists in the payload, a drifted payload never raises, and an event's `when` is
its `starts_at`, decided by `itemtime.py` and not by a second time key here.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from app.composition.facets import Art, Facets, facets_of
from app.composition.itemtime import EVENT_TIME_KEYS

# Payloads in the shape the shipped plugins write, not a summary of them:
# `plugins/rss` and `plugins/all_events`.
ARTICLE = {
    "title": "The riverbank vote",
    "url": "https://example.test/riverbank",
    "summary": "The council approved the plan after four hours.",
    "body": [{"kind": "paragraph", "text": "The vote was seven to four."}],
    "image": {"url": "https://example.test/plate.jpg", "alt": "The river"},
    "author": "A. Reporter",
    "published_at": "2026-10-31T09:00:00+00:00",
}
EVENT = {
    "starts_at": "2026-11-14T19:30:00+00:00",
    "date_text": "Sat 14 Nov",
    "location": "The Old Hall, Bristol",
    "timezone": "Europe/London",
}


def _strings(facets: Facets) -> list[str]:
    values = [
        facets.title,
        facets.subtitle,
        facets.art.url if facets.art else None,
        facets.place,
        facets.badge,
        facets.summary,
    ]
    return [value for value in values if value]


@pytest.mark.parametrize(
    ("item_type", "title", "payload"),
    [
        ("article", ARTICLE["title"], ARTICLE),
        ("event", "Autumn lecture", EVENT),
        (
            "podcast",
            "Episode seven",
            {
                "show": "The Long Walk",
                "image": {"url": "https://example.test/show-art.png", "width": 400, "height": 400},
                "length_hint": {"duration": 2940},
                "published_at": "2026-10-30T06:00:00+00:00",
            },
        ),
        (
            "video",
            "A short film",
            {
                "channel": "Field Notes",
                "thumbnail": {"url": "https://example.test/film.jpg"},
                "length_hint": {"duration": 610},
            },
        ),
        (
            "release",
            "v2.4.0",
            {"repository": "thedailytea", "version": "v2.4.0"},
        ),
        (
            "status_event",
            "Listings sync delayed",
            {"service": "Listings", "status": "Degraded"},
        ),
        (
            "track",
            "A song",
            {
                "subtitle": "The band",
                "badge": "Side A",
                "place": "Studio Two",
                "image": {"url": "https://example.test/cover.jpg", "width": 600, "height": 600},
            },
        ),
    ],
)
def test_facets_are_views_of_stored_fields(
    item_type: str, title: object, payload: dict[str, object]
) -> None:
    """Every string a look can print is a stored field or a substring of one."""
    stored = json.dumps({"title": title, "payload": payload})
    facets = facets_of(item_type, str(title), payload)
    for value in _strings(facets):
        assert value in stored, f"{item_type} invented text: {value!r}"


def test_facets_ignore_drifted_payload() -> None:
    """Wrong types are ignored, never raised: a bad item cannot break a page."""
    drifted = {
        "title": ["not", "a", "string"],
        "subtitle": 7,
        "image": {"url": 12, "width": "wide", "height": -3},
        "author": {"name": "A. Reporter"},
        "published_at": "not a date",
        "starts_at": "2026-11-14T19:30:00",
        "location": [],
        "badge": {"text": "Live"},
        "length_hint": "90 minutes",
        "summary": 0,
        "tags": "longform",
    }
    for item_type in ("article", "event", "video", "audio", "release", "status_event", "unknown"):
        facets = facets_of(item_type, None, drifted)
        assert isinstance(facets, Facets)
        assert facets.title == ""
        assert facets.subtitle is None
        assert facets.art is None
        assert facets.when is None
        assert facets.duration_s is None
        assert facets.place is None
        assert facets.badge is None
        assert facets.summary is None


def test_facets_when_uses_itemtime() -> None:
    """An event's `when` is `starts_at`, and it says so as `starts`."""
    assert EVENT_TIME_KEYS["event"] == "starts_at"
    facets = facets_of("event", "Autumn lecture", EVENT)
    assert facets.when == datetime(2026, 11, 14, 19, 30, tzinfo=UTC)
    assert facets.when_kind == "starts"
    assert facets.place == "The Old Hall, Bristol"


def test_facets_when_is_published_for_an_article() -> None:
    facets = facets_of("article", ARTICLE["title"], ARTICLE)
    assert facets.when == datetime(2026, 10, 31, 9, 0, tzinfo=UTC)
    assert facets.when_kind == "published"


def test_facets_ignore_a_naive_timestamp() -> None:
    """A time without a zone cannot order anything, so it is `None`."""
    payload = {**EVENT, "starts_at": "2026-11-14T19:30:00"}
    assert facets_of("event", "Autumn lecture", payload).when is None


def test_facets_art_keeps_the_declared_box() -> None:
    declared = dict(
        ARTICLE, image={"url": "https://example.test/a.jpg", "width": 800, "height": 450}
    )
    assert facets_of("article", "Story", declared).art == Art(
        url="https://example.test/a.jpg", aspect=(800, 450)
    )


def test_facets_art_falls_back_to_the_type_aspect() -> None:
    """`rss` writes no width or height; the type supplies the box."""
    article = facets_of("article", "Story", ARTICLE)
    assert article.art is not None
    assert article.art.aspect == (16, 9)
    podcast = facets_of("podcast", "Episode", ARTICLE)
    assert podcast.art is not None
    assert podcast.art.aspect == (1, 1)


def test_facets_of_an_unknown_type_reads_the_generic_keys() -> None:
    """A dropped-in plugin gets every look for free (docs/plugins.md §3)."""
    facets = facets_of(
        "some_plugin_type",
        "An item",
        {
            "subtitle": "A subtitle",
            "image": {"url": "https://example.test/x.png"},
            "place": "Online",
            "badge": "New",
            "summary": "One line.",
            "length_hint": {"duration": 120},
        },
    )
    assert facets.subtitle == "A subtitle"
    assert facets.place == "Online"
    assert facets.badge == "New"
    assert facets.summary == "One line."
    assert facets.duration_s == 120
    assert facets.art is not None


def test_facets_never_compose_a_sentence() -> None:
    """A long-read label is printed only when the item carries the tag."""
    tagged = dict(ARTICLE, tags=["longform"])
    assert facets_of("article", "Story", tagged).badge == "Long read"
    assert facets_of("article", "Story", ARTICLE).badge is None
