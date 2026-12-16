"""A suite's arrangement is negotiated with its page (`suite.arrangement`, `suite.room_share`).

The 2 December night, a4 p19: the Veritasium suite stood across (a lead beside one sub cell,
the third story shed) and left 329 px of the page empty. The row now offers the lead over its
cast first, and the page keeps it only when it fits the share of the body the style allows:

- the real night prints all three stories on one poster page, the lead hung off the foot;
- `suite.arrangement = across` is the old paper (the parameter test: only data changes);
- a room share too small for the cast keeps the row across (the negotiation falls back).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DAY = "day-2026-12-02"
sys.path.insert(0, str(ROOT / "scripts/edition_reel"))


def _suite_page(**labels: str) -> dict:
    if not (ROOT / f"harness-local/corpus/nightly/{DAY}.json").is_file():
        pytest.skip("corpus night absent")
    from compose_days import compose_one

    def restyle(style):
        return style.model_copy(update={"labels": {**style.labels, **labels}}) if labels else style

    result = compose_one(
        DAY,
        corpus_dir=ROOT / "harness-local/corpus/nightly",
        measured_dir=ROOT / "harness-local/corpus/measured",
        restyle=restyle,
    )
    plan = next(f for f in result["bundle"]["frames"] if f["frame"]["frame_id"] == "a4")["plan"]
    return next(
        p
        for p in plan["pages"]
        if any(
            (one.get("group_id") or "").startswith("rundown:desk:youtube")
            for one in p["primitives"]
        )
    )


def _stories(page: dict) -> set[str]:
    return {
        one["item_id"]
        for one in page["primitives"]
        if one["type"] == "picture" and one.get("item_id")
    }


def test_a_portrait_lead_hangs_off_the_foot_and_the_page_is_full() -> None:
    """The poster: the lead's own portrait bleeds off the foot and the right edge."""
    page = _suite_page()
    plates = [
        one
        for one in page["primitives"]
        if one["type"] == "picture" and one["y_px"] + one["h_px"] >= 1121
    ]
    if not plates:
        pytest.skip("the night's Shorts carry no measured pillar: re-measure the corpus night")
    (plate,) = plates
    assert plate["x_px"] + plate["w_px"] >= 792, "the plate bleeds off the right edge too"
    assert plate["h_px"] > plate["w_px"], "a portrait stays a portrait"
    assert len(_stories(page)) == 3
    assert not [one for one in page["primitives"] if one["role"] == "folio" and one["x_px"] > 400]


def test_across_is_the_old_paper_and_a_small_room_share_falls_back_to_it() -> None:
    across = _suite_page(**{"suite.poster": "off", "suite.arrangement": "across"})
    assert len(_stories(across)) == 2
    cramped = _suite_page(**{"suite.poster": "off", "suite.room_share": "0.3"})
    assert len(_stories(cramped)) == 2
