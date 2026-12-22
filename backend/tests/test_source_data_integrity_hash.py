"""Content hash covers every facts-consumed payload field and ignores volatile ones.

The allowlist is the version boundary: a change in a field the facts builder reads
must append a new item version, while per-fetch counters and tracking values must not.
"""

from __future__ import annotations

import pytest

from app.core.ingest_versions import STABLE_FIELDS, content_hash, should_insert_version
from app.services.ingest_store import CONTENT_HASH_VERSION

FACTS_VALUES: dict[str, object] = {
    "source_name": "The Wire",
    "language": "en-US",
    "description": "A stated description.",
    "story": {"state": "fetched", "url": "https://example.test/a", "words": 42},
    "timezone": "Europe/Madrid",
    "venue": "The Hall",
    "address": "1 Harbour Street",
    "price": "12 EUR",
    "date_text": "Sat 14 Nov",
    "steps": ["Boil the water.", "Add the tea."],
    "ingredients": ["250 ml water", "1 tsp tea"],
    "tools": ["A kettle"],
    "yield": "2 cups",
    "total_time": "5 min",
    "shape": "procedure",
    "media_id": 154587,
    "episode": 5,
    "of": 28,
    "watched": 3,
    "aired_at": "2026-11-15T18:00:00+00:00",
    "airs_at": "2026-11-15T18:00:00+00:00",
    "titles": {"english": "Frieren", "native": "葬送のフリーレン"},
    "studio": "Madhouse",
    "studios": [{"id": 1, "name": "Madhouse", "is_animation_studio": True}],
    "relations": [{"relation_type": "SEQUEL", "media_id": 2, "title": "Next"}],
    "banner": "https://example.test/banner.jpg",
    "banner_image": {"url": "https://example.test/banner.jpg"},
    "cover_color": "#112233",
    "color": "#112233",
    "image_extra_large": {"url": "https://example.test/cover.jpg"},
    "next": [{"media_id": 2, "episode": 1, "airs_at": "2026-11-16T18:00:00+00:00"}],
    "nextAiringEpisode": {"episode": 6, "airingAt": 1794852000},
    "next_airing_episode": {"episode": 6, "airing_at": "2026-11-16T18:00:00+00:00"},
    "ordinal": 1,
    "score": {"value": 91, "label": "AniList", "of": 100},
    "season": "FALL",
    "season_year": 2026,
}


def _base() -> dict[str, object]:
    return {"title": "Story", "url": "https://example.test/story", "summary": "Deck."}


@pytest.mark.parametrize("key", sorted(FACTS_VALUES))
def test_a_facts_consumed_field_change_hashes_differently(key: str) -> None:
    before = _base()
    after = {**_base(), key: FACTS_VALUES[key]}
    assert content_hash(before) != content_hash(after)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (
            {"id": "abc123", "duration_s": 100, "channel_title": "Channel"},
            {"id": "abc123", "duration_s": 101, "channel_title": "Channel"},
        ),
        (
            {"id": "abc123", "duration_s": 100, "tags": ["one"]},
            {"id": "abc123", "duration_s": 100, "tags": ["two"]},
        ),
        (
            {"id": "abc123", "duration_s": 100, "default_language": "en"},
            {"id": "abc123", "duration_s": 100, "default_language": "fr"},
        ),
        (
            {"id": "abc123", "duration_s": 100, "channel_title": "One"},
            {"id": "abc123", "duration_s": 100, "channel_title": "Two"},
        ),
    ],
)
def test_a_facts_consumed_video_field_change_hashes_differently(
    before: dict[str, object], after: dict[str, object]
) -> None:
    left = {**_base(), "video": before}
    right = {**_base(), "video": after}
    assert content_hash(left) != content_hash(right)


def test_a_video_stats_change_hashes_equal_and_leaves_the_payload_alone() -> None:
    stats = {"views": 1, "likes": 2, "comments": 3, "as_of": "2026-11-13T00:00:00Z"}
    other = {"views": 9, "likes": 8, "comments": 7, "as_of": "2026-11-14T00:00:00Z"}
    left_video = {"id": "abc123", "duration_s": 100, "stats": stats}
    right_video = {"id": "abc123", "duration_s": 100, "stats": other}
    left = {**_base(), "video": left_video}
    right = {**_base(), "video": right_video}
    assert content_hash(left) == content_hash(right)
    assert left_video["stats"] == stats
    assert right_video["stats"] == other


@pytest.mark.parametrize("counter", ["subscribers", "videos", "views"])
def test_each_video_channel_counter_is_volatile(counter: str) -> None:
    left = {
        **_base(),
        "video": {"id": "abc123", "channel": {"title": "Channel", counter: 1}},
    }
    right = {
        **_base(),
        "video": {"id": "abc123", "channel": {"title": "Channel", counter: 2}},
    }
    assert content_hash(left) == content_hash(right)


def test_video_channel_counters_do_not_mutate_the_payload() -> None:
    channel = {"title": "Channel", "subscribers": 1, "videos": 2, "views": 3}
    bumped = {**channel, "subscribers": 10, "videos": 20, "views": 30}
    left_video = {"id": "abc123", "duration_s": 100, "channel": channel}
    right_video = {"id": "abc123", "duration_s": 100, "channel": bumped}
    assert content_hash({**_base(), "video": left_video}) == content_hash(
        {**_base(), "video": right_video}
    )
    assert left_video["channel"] == channel
    assert right_video["channel"] == bumped


def test_a_video_channel_title_change_hashes_differently() -> None:
    left = {**_base(), "video": {"id": "abc123", "channel": {"title": "One"}}}
    right = {**_base(), "video": {"id": "abc123", "channel": {"title": "Two"}}}
    assert content_hash(left) != content_hash(right)


@pytest.mark.parametrize(
    ("key", "before", "after"),
    [
        ("comment_count", 12, 13),
        ("tracking_id", "one", "two"),
        ("news", {"counter": 1}, {"counter": 2}),
    ],
)
def test_volatile_payload_fields_keep_the_same_hash(
    key: str, before: object, after: object
) -> None:
    left = {**_base(), key: before}
    right = {**_base(), key: after}
    assert content_hash(left) == content_hash(right)


def test_a_video_duration_reversion_appends_every_time() -> None:
    first = content_hash({**_base(), "video": {"id": "abc123", "duration_s": 100}})
    second = content_hash({**_base(), "video": {"id": "abc123", "duration_s": 101}})
    third = content_hash({**_base(), "video": {"id": "abc123", "duration_s": 100}})
    assert should_insert_version(new_hash=first, latest_hash=None)
    assert should_insert_version(new_hash=second, latest_hash=first)
    assert should_insert_version(new_hash=third, latest_hash=second)


def test_the_hash_version_advances_with_the_extended_allowlist() -> None:
    assert CONTENT_HASH_VERSION == 6
    assert "video" in STABLE_FIELDS
    assert "language" in STABLE_FIELDS
