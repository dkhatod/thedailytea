from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

LIVE_DESK_DAY = "live-2026-11-16-refetched-desks"


def load_live_house_bundles() -> Mapping[str, Any]:
    from app.curated.probes import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the captured corpus is not in this checkout")
    bundles = review.read_house_bundles((LIVE_DESK_DAY,))
    assert list(bundles) == [LIVE_DESK_DAY], f"expected only {LIVE_DESK_DAY}, got {list(bundles)}"
    return bundles
