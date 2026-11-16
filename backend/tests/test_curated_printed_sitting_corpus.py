"""Every captured real day keeps its stated sitting in every rendered frame."""

import pytest

from app.curated.dev import review


def test_each_corpus_day_keeps_its_printed_sitting() -> None:
    if not review.CORPUS.is_dir() or not list(review.CORPUS.glob('*.json')):
        pytest.skip('private real-day corpus is not available')
    bundles = review.build_real_bundles()
    assert bundles
    for name, bundle in bundles.items():
        assert bundle['frames'], name
        for frame in bundle['frames']:
            assert 'plan' in frame, (name, frame)
            codes = [finding['code'] for finding in frame['findings']]
            assert 'length.over_sitting' not in codes, (name, frame['frame']['frame_id'])
