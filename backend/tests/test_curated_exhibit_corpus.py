"""The exhibit's frame-bound proof on the captured corpus, in both frames.

The fixture test proves the plate's arithmetic. This one proves the consumer's result on the
raw days where the r10 eye found the overflow: on every page that stages a plate, every
primitive the reader draws ends inside the frame's body box, above the folio.
"""

from __future__ import annotations

import pytest

from app.curated.dev.review import build_real_bundles

STAGED_GROUP = "exhibit:"


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_no_staged_page_prints_past_its_frame(frame_id: str) -> None:
    """The corpus's staged pages keep all non-folio ink inside the body box."""
    bundles = build_real_bundles()
    if not bundles:
        pytest.skip("the captured corpus is not in this checkout")
    over: list[tuple[str, int, int]] = []
    for name, bundle in bundles.items():
        for frame in bundle["frames"]:
            if frame["frame"]["frame_id"] != frame_id or frame["plan"] is None:
                continue
            box = frame["frame"]
            bottom = box["height_px"] - box["margin_bottom_px"]
            for page in frame["plan"]["pages"]:
                primitives = page["primitives"]
                if not any(
                    (part.get("group_id") or "").startswith(STAGED_GROUP) for part in primitives
                ):
                    continue
                deepest = max(
                    (
                        part["y_px"] + part["h_px"]
                        for part in primitives
                        if part.get("role") != "folio"
                    ),
                    default=0,
                )
                if deepest > bottom:
                    over.append((name, page["n"], deepest - bottom))
    assert over == [], f"{frame_id} staged pages print past the folio: {over}"
