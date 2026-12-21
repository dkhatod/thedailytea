"""The labelled AniList duplicates collapse to one print on the live day.

Reads the label file's ids only; no item text, title or URL is written here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.curated.editor.dedup import without_repeats
from app.curated.probes import review
from tests.test_curated_editor_corpus import requires_corpus

ROOT = Path(__file__).resolve().parents[2]
DUPES = (
    ROOT / "harness-local" / "agent-workflow" / "evidence" / "r11-labels" / "anilist_dupes.jsonl"
)


@pytest.mark.slow
@pytest.mark.skipif(not DUPES.is_file(), reason="the AniList label file is absent")
@requires_corpus
def test_the_named_anilist_duplicates_collapse_and_nothing_else_does() -> None:
    """The label file's ids decide: each labelled component prints exactly once.

    Reads ids only; no item text, title or URL is written to the test or its failure.
    """
    pairs = [json.loads(line) for line in DUPES.read_text().splitlines()]
    parent: dict[str, str] = {}

    def root(item_id: str) -> str:
        parent.setdefault(item_id, item_id)
        while parent[item_id] != item_id:
            parent[item_id] = parent[parent[item_id]]
            item_id = parent[item_id]
        return item_id

    for pair in pairs:
        parent[root(pair["a"])] = root(pair["b"])
    expected = {root(item_id) for item_id in parent}

    raw = json.loads((review.CORPUS / "live-2026-11-16.json").read_text())
    labelled = {str(item["item_id"]) for item in raw["items"]} & set(parent)
    assert labelled == set(parent), (
        f"{len(set(parent) - labelled)} labelled ids are not on this day"
    )
    pool = [item for item in review._real_pool(raw["items"]) if item.item_id in labelled]
    kept, merged = without_repeats(pool)
    kept_ids = {item.item_id for item in kept}
    assert {root(item_id) for item_id in kept_ids} == expected, (
        f"{len(kept_ids)} kept for {len(expected)} labelled components"
    )
    assert len(kept_ids) == len(expected), f"{len(kept_ids) - len(expected)} extra prints"
    assert {merged[item_id] for item_id in merged} <= kept_ids
    assert all(root(item_id) == root(standing) for item_id, standing in merged.items())
