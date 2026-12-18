"""The stage environment drops make's sub-make depth so a stage can run `make` as a door.

Split from `test_verify_stages.py` (at its recorded 175-line budget) when the MAKELEVEL case
landed; the rest of that file owns the stage attribution and exit codes.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import verify_stages  # noqa: E402  # pyrefly: ignore[missing-import]


def test_stage_env_drops_make_level_so_a_stage_runs_make_as_a_door(monkeypatch) -> None:
    """GNU make 4.3 prints `make[1]: Entering directory` for a child it thinks is a sub-make.

    A stage that spawns `make` inherited the outer recipe's `MAKELEVEL`, so on the Linux runner the
    banner entered a page whose lines are pinned. macOS make 3.81 does not auto-enable it; the
    env vars are set here because the reader is the variable, not the make version.
    """
    monkeypatch.setenv("MAKELEVEL", "1")
    monkeypatch.setenv("MAKEFLAGS", "w")
    monkeypatch.setenv("MFLAGS", "-w")
    monkeypatch.setenv("KEEP_ME", "yes")
    env = verify_stages.stage_env()
    assert "MAKELEVEL" not in env and "MFLAGS" not in env
    # HEAD replaces MAKEFLAGS with the banner flag rather than leaving it unset (the suite's
    # `make help`/`make selftest` page pins expect no `Entering directory` banner under GNU Make).
    assert env["MAKEFLAGS"] == "--no-print-directory"
    assert env["KEEP_ME"] == "yes"
