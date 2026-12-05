"""The rest page is a whole sheet (`beat.sheet_sections`), judged on the real night."""

from __future__ import annotations

import pytest


def test_the_rest_is_a_whole_sheet_on_the_real_night() -> None:
    """The 2 Dec a4 rest: no running head, the picture runs off the trim and the head edge."""
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/edition_reel"))
    if not (root / "harness-local/corpus/nightly/day-2026-12-02.json").is_file():
        pytest.skip("corpus night absent")
    from compose_days import compose_one

    result = compose_one(
        "day-2026-12-02",
        corpus_dir=root / "harness-local/corpus/nightly",
        measured_dir=root / "harness-local/corpus/measured",
    )
    plan = next(f for f in result["bundle"]["frames"] if f["frame"]["frame_id"] == "a4")["plan"]
    rest = next(p for p in plan["pages"] if p["section"] == "breather")
    assert not any(one.get("group_id") == "head:page" for one in rest["primitives"])
    picture = next(one for one in rest["primitives"] if one["type"] == "picture")
    assert (picture["x_px"], picture["y_px"], picture["w_px"]) == (0, 0, 794)


def test_the_sheet_is_a_style_row() -> None:
    """Knob test: with no sheet sections the rest keeps its running head and its margin."""
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/edition_reel"))
    if not (root / "harness-local/corpus/nightly/day-2026-12-02.json").is_file():
        pytest.skip("corpus night absent")
    from compose_days import compose_one

    result = compose_one(
        "day-2026-12-02",
        corpus_dir=root / "harness-local/corpus/nightly",
        measured_dir=root / "harness-local/corpus/measured",
        restyle=lambda style: style.model_copy(
            update={"beat": style.beat.model_copy(update={"sheet_sections": ()})}
        ),
    )
    plan = next(f for f in result["bundle"]["frames"] if f["frame"]["frame_id"] == "a4")["plan"]
    rest = next(p for p in plan["pages"] if p["section"] == "breather")
    assert any(one.get("group_id") == "head:page" for one in rest["primitives"])
    picture = next(one for one in rest["primitives"] if one["type"] == "picture")
    assert picture["y_px"] > 0
