"""The exhibit's frame-bound proof on the captured corpus, in both frames.

The fixture test proves the plate's arithmetic. This one proves the consumer's result on the
raw days where the r10 eye found the overflow: on every page that stages a plate, every
primitive the reader draws ends inside the frame's body box, above the folio.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.curated.probes import review
from tests.test_curated_editor_corpus import requires_corpus

STAGED_GROUP = "exhibit:"


@requires_corpus
def test_read_house_bundles_cannot_change_a_peer_or_the_source() -> None:
    """A read view is inert; a caller that edits takes its own copy.

    The snapshot boundary moved into `dev/bundle_snapshot.reader` (the reader closes over its
    source), so the test reads the real boundary: the house view refuses an assignment, and
    the copy `build_real_bundles` hands an editor cannot reach the cache a peer reads.
    """
    accessor: Any = getattr(review, "read_house_bundles", None)
    assert accessor is not None, "the house snapshot needs a read-only accessor"

    review.read_house_bundles.cache_clear()
    try:
        first = review.read_house_bundles()
        assert first, "the house snapshot holds no captured day"
        second = review.read_house_bundles()
        name = next(iter(first))
        label = first[name]["label"]
        with pytest.raises(TypeError):
            first[name]["label"] = "touched by a reader"
        with pytest.raises(TypeError):
            first[name]["frames"][0] = {"plan": {"pages": []}}
        assert second[name]["label"] == label

        copied = review.build_real_bundles()
        copied[name]["label"] = "touched by an editor"
        assert first[name]["label"] == label
        assert review.build_real_bundles()[name]["label"] == label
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
