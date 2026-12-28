"""Real-tree precheck: a diff selecting this file skips its scratch cases inside precheck."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_land_precheck as base  # pyrefly: ignore[missing-import]
from test_land_precheck import ScratchPool  # pyrefly: ignore[missing-import]

scratch_pool = base.scratch_pool
DEPTH_ENV = "LAND_PRECHECK_DEPTH"
if os.environ.get(DEPTH_ENV):
    pytest.skip("inside a scratch tree's precheck run", allow_module_level=True)


def test_a_diff_that_selects_this_file_skips_it_inside_the_precheck(
    scratch_pool: ScratchPool,
) -> None:
    base._case_depth(scratch_pool)
