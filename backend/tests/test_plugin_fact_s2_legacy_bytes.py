"""S2a retained stored versions: legacy payload ItemFacts stay byte-identical."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from app.curated.facts import StoredVersion, build_facts

AT = datetime(2027, 6, 1, 9, 0, tzinfo=UTC)

# why: base 26577dc43 ItemFacts JSON SHA-256 pins retained bytes · build-source-declared-form-1
BASELINE = {
    "generic_article": "90a8b00c6eb666108a815b43510a43d36472e768a624e77c92d10b241d4dea9d",
    "youtube_video": "16611f60c08caf120323814f4a8637cc08ecfa690b46a626247d050d349f85f1",
    "web_recipe_procedure": "7fab7ac794f0783a43e3bebdc1b1ab10707f83d0afcee6da91c9372caa0677b8",
    "anilist_episode": "e00963b5de89232d4eba8240c46294253c9ff436489e5166ddc8d7d4ea34cc17",
}


def _version(
    item_id: str, plugin_id: str, type_: str, payload: dict, outlet: str | None = "A Source"
):
    return StoredVersion(
        item_id=item_id,
        version_id=f"{item_id}-v1",
        source_id="src-1",
        plugin_id=plugin_id,
        type=type_,
        payload=payload,
        title=payload.get("title"),
        url=payload.get("url"),
        published_at=AT,
        outlet=outlet,
    )


def retained_versions() -> dict[str, StoredVersion]:
    return {
        "generic_article": _version(
            "g1",
            "mystery_feed",
            "article@1",
            {
                "title": "A walk by the harbour",
                "url": "https://example.invalid/walk",
                "description": "A short walk beside the water.",
                "summary": "A short walk beside the water.",
                "place": "Harbour",
                "length_hint": {"kind": "words", "value": 600},
                "image": {
                    "url": "https://example.invalid/walk.jpg",
                    "width": 1200,
                    "height": 800,
                },
            },
        ),
        "youtube_video": _version(
            "y1",
            "youtube",
            "video@1",
            {
                "title": "A ferry crossing",
                "url": "https://example.invalid/video",
                "author": "Pier Weekly",
                "body": [{"kind": "paragraph", "text": "We crossed the estuary at dawn."}],
                "video": {
                    "channel_title": "Pier Weekly",
                    "duration_s": 2206,
                    "stats": {
                        "views": 4205,
                        "likes": 80,
                        "as_of": "2027-06-01T09:00:00+00:00",
                    },
                    "thumbnail": {
                        "url": "https://example.invalid/thumb.jpg",
                        "width": 1280,
                        "height": 720,
                    },
                },
            },
            outlet=None,
        ),
        "web_recipe_procedure": _version(
            "w1",
            "web_recipe",
            "article@1",
            {
                "title": "A loaf",
                "url": "https://example.invalid/loaf",
                "shape": "procedure",
                "summary": "One loaf, one afternoon.",
                "source_name": "A Kitchen",
                "body": [{"kind": "paragraph", "text": "Heat the oven before mixing."}],
                "steps": ["Heat the oven.", "Bake the loaf."],
                "ingredients": ["200 g flour", "150 ml water"],
                "tools": ["loaf tin"],
                "yield": "1 loaf",
                "total_time": "1 hr 30 min",
            },
        ),
        "anilist_episode": _version(
            "a1",
            "anilist",
            "episode@1",
            {
                "title": "Black Clover: Episode 7",
                "url": "https://anilist.co/anime/151807?episode=7",
                "summary": "Episode 7 of 12 aired Sat 15 Nov.",
                "media_id": 151807,
                "episode": 7,
                "episodes": 12,
                "title_native": "ブラッククローバー",
            },
            outlet="AniList",
        ),
    }


def test_retained_stored_version_item_facts_bytes_are_identical() -> None:
    for name, version in retained_versions().items():
        raw = build_facts(version).model_dump_json()
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        assert digest == BASELINE[name], name
