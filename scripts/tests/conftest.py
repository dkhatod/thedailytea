"""Fixtures for the harness's own suite (`scripts/tests`).

**Why a directory conftest.** `scripts/run_drills.py` writes its log into `/tmp/drills/logs`, an
evidence path only `make drills` creates, and four tests here drive `run_check` directly. Left
alone they passed on a machine that had already run the drill and red on every fresh one with
`FileNotFoundError: /tmp/drills/logs/*.log` -- a test reading the ambient machine, which
LAW-QUEUE 56 names as a coin. The runner reads `LOGDIR` at call time, so pointing it at the test's
own temp directory is the whole fix, and the drill keeps its real evidence path. It lives here
rather than in that test file because the file sits on its size budget exactly: a fixture there is
growth, and the budget is not the thing to raise.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts import run_drills


@pytest.fixture(autouse=True)
def _drill_logs_under_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_drills, "LOGDIR", tmp_path)
