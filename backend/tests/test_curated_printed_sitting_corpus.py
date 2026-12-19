"""Every captured real day keeps its stated sitting in every rendered frame."""

from typing import Any

import pytest

from app.curated.probes import review

from .test_curated_picture_shape_corpus import real_bundles as real_bundles


def test_each_corpus_day_keeps_its_printed_sitting(
    real_bundles: dict[str, dict[str, Any]],
) -> None:
    if not review.CORPUS.is_dir() or not list(review.CORPUS.glob("*.json")):
        pytest.skip("private real-day corpus is not available")
    bundles = real_bundles
    assert bundles
    for name, bundle in bundles.items():
        assert bundle["frames"], name
        for frame in bundle["frames"]:
            assert "plan" in frame, (name, frame)
            codes = [finding["code"] for finding in frame["findings"]]
            assert "length.over_sitting" not in codes, (name, frame["frame"]["frame_id"])
