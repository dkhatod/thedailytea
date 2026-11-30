"""Falsifiers for the real AniList grab's bundle conversion.

The grab must keep the plugin's payload byte-for-byte and name items from the
source and external id, so a repeat capture cannot mint a second story.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from grab_watching import bundle_item, provenance_of  # noqa: E402

ITEM = {
    "external_id": "schedule:2026-11-28",
    "type": "article",
    "title": "Coming up on your list",
    "url": "https://anilist.co/user/itsac3d/animelist?coming=2026-11-28",
    "published_at": datetime(2026, 11, 28, 5, tzinfo=UTC),
    "payload": {"shape": "programme", "next": [{"series": "A", "episode": 9}], "image": None},
}


def test_item_id_is_stable_and_payload_is_unchanged() -> None:
    first = cast(
        dict[str, Any], bundle_item(ITEM, source_id="src-1", source_name="AniList itsac3d")
    )
    again = bundle_item(ITEM, source_id="src-1", source_name="AniList itsac3d")
    assert first == again
    assert first["payload"] == ITEM["payload"]
    assert first["plugin"] == "anilist"
    assert first["facts"]["has_body"] is False


def test_a_different_source_cannot_claim_the_same_item() -> None:
    first = bundle_item(ITEM, source_id="src-1", source_name="A")
    other = cast(dict[str, Any], bundle_item(ITEM, source_id="src-2", source_name="B"))
    assert first["item_id"] != other["item_id"]


def test_provenance_states_window_capture_and_requests() -> None:
    report = cast(
        dict[str, Any],
        provenance_of(
            day="day",
            captured_at="2026-11-30T00:00:00+00:00",
            now_local="2026-11-28T08:00:00-05:00",
            window={"start": "2026-11-21", "end": "2026-11-28"},
            queries={"list": "query"},
            http={"requests": 3},
            counts={"items_added": 1},
        ),
    )
    assert report["captured_at"] == "2026-11-30T00:00:00+00:00"
    assert report["window"]["end"] == "2026-11-28"
    assert report["http"]["requests"] == 3
    assert set(report) >= {"query", "window", "captured_at", "schema"}
    assert json.loads(json.dumps(report)) == report
