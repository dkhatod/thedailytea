"""Release batches: aired episodes of one franchise as one band (ADR-0088 am. 25).

The saved 28 November day states six aired AniList episodes across two shows and
no entries on those episode items. The old engine could not print a release band.
These tests use that real data, plus marked mutations for the franchise and window rules.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from app.curated.contracts.facts import EntryRelation, ItemFacts
from app.curated.editor.batches import dropped_together, group_batches
from app.curated.facts import StoredVersion, build_facts
from app.curated.styles import load_style

SAVED_DAY = (
    Path(__file__).resolve().parents[2]
    / "harness-local"
    / "corpus"
    / "real"
    / "live-2026-11-28-repaired.json"
)
DAY = date(2026, 11, 28)
pytestmark = pytest.mark.skipif(not SAVED_DAY.is_file(), reason="saved day is not local")


def saved_items(title_fragment: str | None = None) -> list[ItemFacts]:
    """Real stored items from the saved day, built through the product's facts path."""
    document = json.loads(SAVED_DAY.read_text())
    items = []
    for item in document["items"]:
        if item.get("plugin") != "anilist":
            continue
        if title_fragment is not None and title_fragment not in item["title"]:
            continue
        published = item.get("published_at")
        version = StoredVersion(
            item_id=item["item_id"],
            version_id=item["version_id"],
            source_id=item.get("source", "saved"),
            plugin_id="anilist",
            type=item["kind"],
            title=item["title"],
            url=item["url"],
            published_at=datetime.fromisoformat(published) if published else None,
            payload=item["payload"],
            outlet="AniList",
        )
        items.append(build_facts(version))
    return items


def episodes() -> list[ItemFacts]:
    return [item for item in saved_items() if item.kind == "episode"]


def aired_at(item: ItemFacts, at: datetime) -> ItemFacts:
    assert item.when is not None
    return item.model_copy(update={"when": item.when.model_copy(update={"at": at})})


def test_style_states_the_binge_thresholds() -> None:
    rules = load_style().release_batches
    assert (rules.min_count, rules.max_hours) == (6, 48)


def test_only_in_window_episodes_join_the_saved_day_bands() -> None:
    bands = group_batches(episodes(), day=DAY)  # type: ignore[arg-type]
    assert len(bands) == 2
    got = {
        band.series_id: (band.batch.first, band.batch.last, band.batch.count)
        for band in bands
        if band.batch
    }
    assert got == {
        "anilist:195516": (9, 9, 1),
        "anilist:195604": (9, 9, 1),
    }
    reasons = [reason for band in bands for reason in band.batch.limits]  # type: ignore[attr-defined]
    assert len([reason for reason in reasons if reason.code == "batch.outside_window"]) == 4


def test_saved_episodes_aired_together_state_a_range() -> None:
    """Marked mutation: keep the six real episode items, move their air instants to the day."""
    at = datetime(2026, 11, 28, 14, tzinfo=UTC)
    items = [aired_at(item, at) for item in episodes()]
    bands = group_batches(items, day=DAY)  # type: ignore[arg-type]
    got = {
        band.series_id: (band.batch.first, band.batch.last, band.batch.count)
        for band in bands
        if band.batch
    }
    assert got == {
        "anilist:195516": (7, 9, 3),
        "anilist:195604": (7, 9, 3),
    }
    reasons = [reason for band in bands for reason in band.batch.limits]  # type: ignore[attr-defined]
    assert all(reason.code != "batch.outside_window" for reason in reasons)


def test_coming_up_box_cannot_become_a_band() -> None:
    boxes = [item for item in saved_items("Coming up on your list") if item.entries]  # type: ignore[attr-defined]
    assert len(boxes) == 1
    assert group_batches(boxes, day=DAY) == ()  # type: ignore[arg-type]


def test_episode_outside_the_window_is_not_in_the_batch_but_says_why() -> None:
    """Marked mutation: two saved episodes of one show are inside the window."""
    items = episodes()
    old = items[0]  # episode 7, 13 November
    near = next(item for item in items if item.series_id == old.series_id and item.episode == 8)
    near = aired_at(near, datetime(2026, 11, 27, 14, tzinfo=UTC))
    kept = [near if item.item_id == near.item_id else item for item in items]
    bands = group_batches(kept, day=DAY)  # type: ignore[arg-type]
    band = next(b for b in bands if b.series_id == old.series_id)  # type: ignore[attr-defined]
    assert band.batch is not None and band.batch.count == 2  # type: ignore[attr-defined]
    assert old.item_id not in band.batch.item_ids  # type: ignore[attr-defined]
    assert any(
        reason.code == "batch.outside_window" and old.item_id in str(reason.params)
        for reason in band.batch.limits  # type: ignore[attr-defined]
    )


def test_a_franchise_prints_one_band_with_a_stated_sub_line() -> None:
    """Marked mutation: shorts media 218532 states PARENT 195516 in the saved capture."""
    at = datetime(2026, 11, 28, 14, tzinfo=UTC)
    child = episodes()[0].model_copy(  # type: ignore[attr-defined]
        update={
            "series_id": "anilist:218532",
            "series": "Maomao no Hitorigoto",
            "when": episodes()[0].when.model_copy(update={"at": at}),  # type: ignore[attr-defined]
            "relations": (EntryRelation(relation_type="PARENT", media_id=195516, title=None),),
        }
    )
    rest = [aired_at(item, at) for item in episodes() if item.item_id != child.item_id]
    bands = group_batches([child, *rest], day=DAY)  # type: ignore[arg-type]
    band = next(b for b in bands if b.series_id == "anilist:195516")  # type: ignore[attr-defined]
    assert band.batch is not None  # type: ignore[attr-defined]
    assert [sub.series_id for sub in band.batch.sublines] == ["anilist:218532"]  # type: ignore[attr-defined]
    assert band.batch.count == 3  # type: ignore[attr-defined]
    assert band.batch.last == 9  # type: ignore[attr-defined]
    assert any(reason.code == "batch.franchise_subline" for reason in band.batch.limits)  # type: ignore[attr-defined]


def test_binge_uses_style_count_and_aired_window() -> None:
    rules = load_style().release_batches
    dropped = dropped_together(6, timedelta(0), rules=rules)
    assert dropped
    assert not dropped_together(6, timedelta(hours=49), rules=rules)
    assert not dropped_together(5, timedelta(0), rules=rules)
    # One stated instant states a window of zero hours, never a guess of 49.
    assert dropped_together(6, None, rules=rules)
