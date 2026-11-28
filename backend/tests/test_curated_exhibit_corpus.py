"""The exhibit's frame-bound proof on the captured corpus, in both frames.

The fixture test proves the plate's arithmetic. This one proves the consumer's result on the
raw days where the r10 eye found the overflow: on every page that stages a plate, every
primitive the reader draws ends inside the frame's body box, above the folio.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.curated.dev import review

STAGED_GROUP = "exhibit:"


def test_read_house_bundles_cannot_change_a_peer_or_the_source(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A read view is inert; a caller that edits takes its own copy."""
    accessor: Any = getattr(review, "read_house_bundles", None)
    assert accessor is not None, "the house snapshot needs a read-only accessor"

    source: dict[str, dict[str, Any]] = {
        "a-day": {
            "label": "house",
            "frames": [{"plan": {"pages": [{"n": 1}]}}],
        }
    }
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    monkeypatch.setattr(review, "CORPUS", corpus)
    monkeypatch.setattr(review, "REFETCHED", tmp_path / "absent")
    monkeypatch.setattr(review, "_house_bundles", lambda: source)
    review.read_house_bundles.cache_clear()
    try:
        first = review.read_house_bundles()
        second = review.read_house_bundles()
        with pytest.raises(TypeError):
            first["a-day"]["label"] = "touched by a reader"
        with pytest.raises(TypeError):
            first["a-day"]["frames"][0]["plan"]["pages"][0] = {"n": 2}
        assert second["a-day"]["label"] == "house"
        assert source["a-day"]["frames"][0]["plan"]["pages"] == [{"n": 1}]

        copied = review.build_real_bundles()
        assert copied["a-day"]["label"] == "house"
        copied["a-day"]["frames"][0]["plan"]["pages"][0]["n"] = 2
        assert source["a-day"]["frames"][0]["plan"]["pages"] == [{"n": 1}]
        assert first["a-day"]["frames"][0]["plan"]["pages"][0]["n"] == 1
    finally:
        review.read_house_bundles.cache_clear()


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_no_staged_page_prints_past_its_frame(frame_id: str) -> None:
    """The corpus's staged pages keep all non-folio ink inside the body box."""
    bundles = review.read_house_bundles()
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
