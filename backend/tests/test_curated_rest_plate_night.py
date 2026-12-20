"""A room-wire rows pair vetoed on the spent picture key; a synthetic plate twin keeps the law."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DAY = "room-wire-2026-12-02"
REASON = "the owner's real corpus day is absent; harness-local/corpus/real is untracked"


def _bundle() -> dict:
    if not (ROOT / "harness-local/corpus/real" / f"{DAY}.json").is_file():
        pytest.skip(REASON)
    sys.path.insert(0, str(ROOT / "scripts/edition_reel"))
    from compose_days import compose_one

    return compose_one(
        DAY,
        corpus_dir=ROOT / "harness-local/corpus/real",
        measured_dir=ROOT / "harness-local/corpus/measured",
    )["bundle"]


def test_room_wire_rows_pair_refuses_the_spent_picture_key() -> None:
    bundle = _bundle()
    move = next(
        one for one in bundle["editorial"]["art"]["moves"] if one["code"] == "breathing_page"
    )
    assert move["params"]["because"] == "rows"
    assert move["params"]["slot"] == "news"
    assert move["params"]["form"] == "still"
    for frame_id in ("a4", "phone"):
        drawn = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == frame_id)
        plan = drawn["plan"]
        assert not [page for page in plan["pages"] if page["section"] in ("breather", "opener")]
        refused = [
            reason for reason in plan["findings"] if reason["code"] == "art.breathing_page_refused"
        ]
        assert len(refused) == 1
        assert refused[0]["params"]["why"] == "spent_art"
        assert refused[0]["params"]["because"] == "rows"
        assert refused[0]["params"]["slot"] == "news"
        assert refused[0]["params"]["available"] == 0
        assert refused[0]["params"]["before"] >= 8
        assert refused[0]["params"]["after"] >= 8
