"""Day-29 falsifier: an AniList synopsis card cannot take the cover lead.

The owner's rule: "anime j showcases anilist episodes only atm". A ranking, story
or library card is not an aired episode; it may stay in More, but it must not
consume the editor's lead or print as a story outside More.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.curated.probes import review

CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "nightly"

requires_corpus = pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason="the private corpus is absent; harness-local/ is untracked",
)


@requires_corpus
def test_the_day29_anilist_card_does_not_take_the_cover_lead() -> None:
    day = review.one_day_edition("day-2026-11-29", directory=CORPUS, desks=True)
    by_id = {item.item_id: item for item in day.pool}
    assert day.plan.lead is not None, "this real morning has a cover lead"
    lead = by_id[day.plan.lead]
    assert not (lead.source_name == "AniList" and lead.episode is None), (
        lead.title,
        lead.shape,
    )
    cards = [
        item
        for item in day.pool
        if item.source_name == "AniList" and item.episode is None and "Aoashi" in (item.title or "")
    ]
    assert cards, "the pinned morning no longer states the real AniList card"
    featured = {feature.item_id for feature in day.plan.features}
    assert all(item.item_id not in featured for item in cards), "a card became a story"
    rows = {item_id for group in day.plan.rundown for item_id in group.item_ids}
    stated = [
        day.plan.rundown_reasons[item.item_id]
        for item in cards
        if item.item_id in rows and item.item_id in day.plan.rundown_reasons
    ]
    assert stated, "the refused card has no typed reason the reader can check"
    assert all(reason.code == "eligibility.not_aired" for reason in stated)
