"""Real-tree precheck: lint, doc-freshness and shared scratch-tree cases."""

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


def test_an_e501_in_a_touched_file_reds_the_static_stage(scratch_pool: ScratchPool) -> None:
    base._case_e501(scratch_pool)


def test_an_expired_doc_page_reds_the_freshness_stage(scratch_pool: ScratchPool) -> None:
    base._case_fresh(scratch_pool)


def test_scratch_cases_share_one_synced_tree(
    scratch_pool: ScratchPool, monkeypatch: pytest.MonkeyPatch
) -> None:
    base._case_share(scratch_pool, monkeypatch)
