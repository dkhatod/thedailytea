"""The rest plate builds and bleeds on a real night whose dominating still is unprinted.

`room-wire-2026-12-02` (owner corpus `real/`, 740 items) leaves `fc076b69-715f-4713-8f3d-6735f4a55baa`
(1672x941) out of every other page's pictures, so `flow/furniture/breather.py` picks `PLATE`
over the run's quote and `bled()` runs the picture to the trim (a4 x=0 w=794; phone x=0 w=389).
`test_curated_rest_sheet.py` keeps the 1 Dec quote oracle; `test_curated_rest_plate.py` keeps
the unit rules for plate_width/bleeds.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DAY = "room-wire-2026-12-02"
STILL = "fc076b69-715f-4713-8f3d-6735f4a55baa"
REASON = "the owner's real corpus day is absent; harness-local/corpus/real is not carried by a worktree"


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


def test_the_rest_plate_prints_and_bleeds_to_the_trim() -> None:
    bundle = _bundle()
    for frame_id in ("a4", "phone"):
        drawn = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == frame_id)
        rests = [page for page in drawn["plan"]["pages"] if page["section"] == "breather"]
        assert len(rests) == 1, frame_id
        rest = rests[0]
        picture = next(
            one
            for one in rest["primitives"]
            if one["type"] == "picture" and one.get("group_id") == f"air:{STILL}"
        )
        assert picture["x_px"] == 0, "the plate starts at the paper's own edge"
        assert picture["w_px"] >= drawn["frame"]["width_px"] - 2, "the plate spans the trim"
        assert not [
            page
            for page in drawn["plan"]["pages"]
            if page is not rest
            and any(
                one["type"] == "picture" and one.get("item_id") == STILL
                for one in page["primitives"]
            )
        ], "the still was unprinted before the rest"
