"""The beacon rule must read a tracking path, not a YouTube id that starts with it."""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import BodyEdit, refusal_of
from app.curated.facts import StoredVersion, build_facts

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)
VIDEO_ID = "tr4b6c9x2p1"
STORY = "The harbour board approved the repair budget on Tuesday."


def version(plugin: str, payload: dict[str, object]) -> StoredVersion:
    return StoredVersion(
        item_id="clean-beacon",
        version_id="clean-beacon-v1",
        source_id="videos",
        plugin_id=plugin,
        type="video" if plugin == "youtube" else "article",
        payload=payload,
        title="A harbour repair",
        url="https://news.example.test/harbour-repair",
        published_at=AT,
        outlet="Harbour News",
    )


def youtube(video_id: str) -> dict[str, object]:
    return {
        "title": "A harbour repair",
        "summary": STORY,
        "author": "Harbour Channel",
        "video": {"id": video_id, "channel_title": "Harbour Channel", "duration_s": 240},
        "image": {
            "url": "https://i.ytimg.com/vi/placeholder/hqdefault.jpg",
            "width": 480,
            "height": 360,
            "alt": "A still of the harbour",
        },
        "body": [{"kind": "paragraph", "text": STORY}],
    }


def picture_still(url: str) -> dict[str, object]:
    return {
        "title": "A harbour repair",
        "summary": STORY,
        "author": "Ana Ruiz",
        "image": {"url": url, "width": 240, "height": 135, "alt": "The repaired harbour wall"},
        "body": [{"kind": "paragraph", "text": STORY}],
    }


def test_a_youtube_id_that_starts_with_tr_keeps_its_still() -> None:
    facts = build_facts(version("youtube", youtube(VIDEO_ID)))
    assert facts.picture is not None
    assert VIDEO_ID in (facts.picture.url or "")
    assert not any(edit.kind == "beacon" for edit in facts.body_edits)
    assert refusal_of(facts) is None


def test_a_real_tracking_path_is_still_a_beacon() -> None:
    facts = build_facts(version("rss", picture_still("https://metrics.example.test/tr?id=7")))
    assert facts.picture is None
    assert BodyEdit(kind="beacon", text="https://metrics.example.test/tr?id=7") in facts.body_edits
    assert refusal_of(facts) == "no_picture"


def test_a_tracking_query_on_a_picture_is_still_a_beacon() -> None:
    url = "https://cdn.example.test/harbour.jpg?tr=29"
    facts = build_facts(version("rss", picture_still(url)))
    assert facts.picture is None
    assert BodyEdit(kind="beacon", text=url) in facts.body_edits
