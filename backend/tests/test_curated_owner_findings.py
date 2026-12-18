"""Owner's live-day A4 evidence: inspect the recorded page plan, not screenshots.

This local review bundle is a snapshot. Rebuild it after a fix before rerunning these
checks; it is not a self-refreshing compositor regression fixture.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import pytest

BUNDLE = (
    Path(__file__).resolve().parents[2]
    / "harness-local/review"
    / "live-2026-11-16-refetched-desks.json"
)


def _pages() -> list[dict]:
    if not BUNDLE.exists():
        pytest.skip(
            "the local review bundle is not in this checkout; rebuild it with "
            "python -m app.curated.probes.review to run the owner's evidence checks"
        )
    bundle = json.loads(BUNDLE.read_text())
    return next(
        frame["plan"]["pages"] for frame in bundle["frames"] if frame["frame"]["frame_id"] == "a4"
    )


def test_news_briefs_do_not_repeat_the_same_title_and_summary() -> None:
    # Compare the reader-visible title and summary, not merely item IDs: the live
    # duplicate has two distinct IDs. Restrict to the news briefing body rows.
    entries = defaultdict(list)
    for page in _pages():
        if page["n"] not in (6, 7, 8):
            continue
        by_item = defaultdict(list)
        for primitive in page["primitives"]:
            if primitive["type"] == "text" and primitive["item_id"]:
                by_item[primitive["item_id"]].append(primitive)
        for item_id, primitives in by_item.items():
            titles = [p for p in primitives if p["role"] == "body"]
            labels = [p for p in primitives if p["role"] == "label"]
            if len(titles) != 1 or len(labels) < 2:
                continue

            def words(primitive: dict) -> str:
                return " ".join(line["text"] for line in primitive["lines"])

            entries[(words(titles[0]), words(labels[0]))].append((page["n"], item_id))
    duplicates = {key: places for key, places in entries.items() if len(places) > 1}
    assert not duplicates, f"duplicate news briefs: {duplicates}"


def test_lead_opener_picture_is_not_repeated_in_continuation() -> None:
    pages = _pages()
    opener = next(page for page in pages if page["section"] == "lead")
    pictures = {p["src"] for p in opener["primitives"] if p["type"] == "picture" and p["src"]}
    assert pictures, "the recorded lead opener must have a picture"
    repeats = [
        (page["n"], p["picture_item_id"], p["src"])
        for page in pages
        if page["role"] == "body" and page["n"] > opener["n"]
        for p in page["primitives"]
        if p["type"] == "picture" and p["src"] in pictures
    ]
    assert not repeats, f"lead opener picture repeated inside: {repeats}"
