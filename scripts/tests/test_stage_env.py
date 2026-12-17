"""The stage env drops make's jobserver flags and its sub-make depth, then turns the banner off.

A stage spawned by `make` inherited the outer recipe's `MAKELEVEL`; GNU make 4.3 prints
`make[1]: Entering directory` for a child it thinks is a sub-make, and that banner entered a pinned
page on the Linux runner. macOS make 3.81 does not auto-enable it, so the env is set by hand here.
Split out of `test_verify_stages.py` so the recorded budget of that file stays exact through the
landing of the sibling lane that added `--no-print-directory`.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import verify_stages  # noqa: E402  # pyrefly: ignore[missing-import]


def test_stage_env_drops_make_level_so_a_stage_runs_make_as_a_door(monkeypatch) -> None:
    """`MAKELEVEL` is popped; `MAKEFLAGS` is set to `--no-print-directory` and `MFLAGS` is gone."""
    monkeypatch.setenv("MAKELEVEL", "1")
    monkeypatch.setenv("MAKEFLAGS", "w")
    monkeypatch.setenv("MFLAGS", "-w")
    monkeypatch.setenv("KEEP_ME", "yes")
    env = verify_stages.stage_env()
    assert "MAKELEVEL" not in env and "MFLAGS" not in env
    assert env["MAKEFLAGS"] == "--no-print-directory", env["MAKEFLAGS"]
    assert env["KEEP_ME"] == "yes"
