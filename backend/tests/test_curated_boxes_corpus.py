"""Every primitive a captured day states stands inside its frame's content box.

The box rule of `test_curated_boxes.py`, on the private corpus: the fixture editions there are
the mockups, these are the owner's own days, and a day is the station's own compose (the shared
compose cache), not the fixture pipeline.

One node per day and frame, so a failure names the day that drew past the paper and a `-k` run
pays for one day's compose. Measured 13 December 2026 on a cold compose cache: the single node
that looped every day cost 293 s of compose and the 300 s guard killed it before it asserted
anything; a day costs ~27 s, so every node here is far under the guard.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from app.curated.probes.review import CORPUS, MEASURED
from app.curated.styles import load_style

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "edition_reel"))
from compose_days import (  # noqa: E402
    DEFAULT_COMPOSE_CACHE,
    cached_compose,
    engine_key,
    style_sha256,
)

FRAMES = [frame.frame_id for frame in load_style().frames]

#: The captured days, by name, read once at collection: the day is a parameter, not a loop.
DAYS = [path.stem for path in sorted(CORPUS.glob("*.json"))] if CORPUS.is_dir() else []


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")
@pytest.mark.parametrize("frame_id", FRAMES)
@pytest.mark.parametrize("name", DAYS)
def test_a_real_day_draws_nothing_past_the_paper(name: str, frame_id: str) -> None:
    """One captured day, one frame: cover bleeds to the sheet, body text stays in the box.

    The cover's `ground`, `colour_field` and picture `field` are emitted at x=0..page
    width on purpose; judging them by the body margin reports a print defect that
    is not there. Only a body page owes the text measure its left/right margin.
    Bundles come from the shared compose cache: the first lane pays for a day, the rest
    read the same bytes until the engine, style or captured inputs change.
    """
    bundle = cached_compose(
        name,
        corpus_dir=CORPUS,
        measured_dir=MEASURED,
        engine_sha=engine_key(),
        style_hash=style_sha256(),
        cache_dir=DEFAULT_COMPOSE_CACHE,
        desks=False,
    )["bundle"]
    frame = next(one for one in bundle["frames"] if one["frame"]["frame_id"] == frame_id)
    if frame["plan"] is None:
        pytest.skip(f"{name}/{frame_id}: the frame refused to compose")
    plan = frame["plan"]
    box = frame["frame"]
    left = box["margin_left_px"]
    right = left + box["content"]["w_px"]
    out = [
        (page["n"], primitive["type"], primitive["x_px"], primitive["x_px"] + primitive["w_px"])
        for page in plan["pages"]
        for primitive in page["primitives"]
        if primitive["x_px"] < (0 if page.get("section") == "cover" else left)
        or primitive["x_px"] + primitive["w_px"]
        > (box["width_px"] if page.get("section") == "cover" else right)
        if not (primitive["y_px"] + primitive["h_px"] <= box["margin_top_px"])
        if primitive["role"] != "folio"
    ]
    assert not out, f"{name}/{frame_id} (page, type, x, right): {out[:3]} of {box['width_px']}"
    ink = [
        (page["n"], primitive["type"], line["width_px"], primitive["w_px"], line["text"][:40])
        for page in plan["pages"]
        for primitive in page["primitives"]
        for line in primitive.get("lines") or []
        if line["width_px"] > primitive["w_px"] + 1
    ]
    assert not ink, f"{name}/{frame_id} (page, type, ink, box, text): {ink[:3]}"
